import asyncio
import sqlite3
from threading import Event
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from src.agents.codegen_agent import compile_codegen_subgraph
from src.agents.research_agent import compile_research_subgraph
from src.agents.state import AgentState
from src.agents.supervisor import compile_parent_graph
from src.api.main import create_app
from src.eval.evaluators import CodeEvaluator
from src.eval.runner import BenchmarkRunner
from tests.unit.test_phase0 import branch, request
from tests.unit.test_runner import _bench_item


def test_empty_retrieval_terminates(monkeypatch):
    monkeypatch.delenv("QUANTMIND_WEB_SEARCH", raising=False)
    store, model = MagicMock(), MagicMock()
    store.search.return_value = []
    model.chat_structured.return_value = dict(keywords=["empty"], domain="test", intent="test")
    model.chat.side_effect = AssertionError("Decline must not require further model calls")
    graph = compile_research_subgraph(store, model)
    with patch("duckduckgo_search.DDGS") as web:
        events = list(graph.stream(request("empty"), {"recursion_limit": 10}, stream_mode="updates"))
    nodes = [next(iter(event)) for event in events]
    assert nodes == ["parse_query", "hybrid_search", "check_confidence", "web_search",
                     "check_web_results", "graceful_decline"]
    assert store.search.call_count == 1
    web.assert_not_called()
    output = events[-1]["graceful_decline"]["subgraph_outputs"]["research"]
    assert output["error"] == "low_confidence" and not output["citations"]
    assert "insufficient" in output["result"].lower()


def mixed_graph(saver, journal, model):
    # Non-idempotent durable write makes duplicate execution observable.
    def record(state):
        message = state["messages"][-1].content
        with sqlite3.connect(journal) as conn:
            conn.execute("INSERT INTO effects VALUES (?, ?)", (state["user_id"], message))
        output = dict(mode="planning", result="completed " + message, error=None, citations=[])
        return {"subgraph_outputs": {"planning": output}}

    planning = StateGraph(AgentState)
    planning.add_node("record", record)
    planning.add_edge(START, "record")
    planning.add_edge("record", END)
    router = MagicMock()
    router.chat_structured.return_value = dict(primary_mode="codegen", fanout_modes=["planning"],
                                              confidence=1, reason="mixed")
    return compile_parent_graph(branch("research"), compile_codegen_subgraph(model),
                                planning.compile(), branch("interview"), router, checkpointer=saver)


@pytest.fixture
def mixed(tmp_path):
    journal = tmp_path / "journal.sqlite"
    with sqlite3.connect(journal) as conn:
        conn.execute("CREATE TABLE effects (owner text, message text)")
    model = MagicMock()
    model.chat_structured.return_value = {"signal_logic": "hold"}
    model.chat.return_value = SimpleNamespace(text="raise RuntimeError('inert')", model="fake",
                                             latency_ms=1)
    return str(tmp_path / "graph.sqlite"), journal, model


def effects(journal):
    with sqlite3.connect(journal) as conn:
        return conn.execute("SELECT * FROM effects").fetchall()


@pytest.fixture
def no_execution():
    with patch("src.sandbox.SandboxRunner.run", side_effect=AssertionError), patch(
        "subprocess.Popen", side_effect=AssertionError
    ) as popen:
        from src.sandbox import SandboxRunner
        yield
        SandboxRunner.run.assert_not_called()
        popen.assert_not_called()


def test_interrupted_fanout_and_reopen(mixed, no_execution):
    path, journal, model = mixed
    config = {"configurable": {"thread_id": "mixed"}}
    with SqliteSaver.from_conn_string(path) as saver:
        graph = mixed_graph(saver, journal, model)
        first = graph.invoke(request("both"), config)
        iv, = first["__interrupt__"]
        assert effects(journal) == [("alice", "both")]
        model.chat.assert_not_called()
    with SqliteSaver.from_conn_string(path) as saver:
        graph = mixed_graph(saver, journal, model)
        state = graph.invoke(Command(resume={iv.id: iv.value}), config)
        assert set(state["subgraph_outputs"]) == {"planning", "codegen"}
        assert state["final_response"].count("completed both") == 1
        assert "raise RuntimeError" in state["final_response"]
        assert effects(journal) == [("alice", "both")]
        assert not graph.get_state(config).interrupts
        model.chat.assert_called_once()
        model.chat_structured.assert_called_once()
        result = BenchmarkRunner(graph, [CodeEvaluator()]).run_item(
            _bench_item(query="evaluate", eval_criteria={"requires_code": True}))
        assert result.error is None and "Display only" in result.response
        assert len(effects(journal)) == 2


@pytest.mark.anyio
async def test_same_thread_chat_and_resume(monkeypatch, mixed, no_execution):
    path, journal, model = mixed
    token = "t" * 40
    monkeypatch.setenv("QUANTMIND_LOCAL_TOKEN", token)
    monkeypatch.setenv("QUANTMIND_LOCAL_USER", "alice")
    started, release = Event(), Event()

    def slow_response(*args, **kwargs):
        started.set()
        assert release.wait(8)
        return model.chat.return_value

    model.chat.side_effect = slow_response
    with SqliteSaver.from_conn_string(path) as saver:
        graph = mixed_graph(saver, journal, model)
        app = create_app(graph=graph)
        async with app.router.lifespan_context(app), AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test",
            headers={"Authorization": "Bearer " + token}
        ) as client:
            payload = dict(thread_id="one", user_id="alice", message="first")
            iv = (await client.post("/chat", json=payload)).json()["interrupt"]
            resume = dict(thread_id="one", interrupt_id=iv["interrupt_id"],
                          edited_spec=iv["strategy_spec"])
            monkeypatch.setenv("QUANTMIND_LOCAL_TOKEN", "y" * 40)
            client.headers["authorization"] = "Bearer " + "y" * 40
            assert (await client.post("/resume", json=resume)).status_code == 409
            monkeypatch.setenv("QUANTMIND_LOCAL_TOKEN", token)
            client.headers["authorization"] = "Bearer " + token
            assert (await client.post("/chat", json=payload)).status_code == 409
            first = asyncio.create_task(client.post("/resume", json=resume))
            try:
                assert await asyncio.to_thread(started.wait, 5)
                retry = asyncio.create_task(client.post("/resume", json=resume))
                next_chat = asyncio.create_task(client.post("/chat", json={**payload, "message": "next"}))
                await asyncio.sleep(0.1)
                assert not retry.done() and not next_chat.done()
            finally:
                release.set()
            completed, stale, pending = await asyncio.gather(first, retry, next_chat)
            assert completed.status_code == 200 and "Display only" in completed.json()["response"]
            assert stale.status_code == 409
            assert pending.json()["interrupt"]["interrupt_id"] != iv["interrupt_id"]
            assert effects(journal) == [("alice", "first"), ("alice", "next")]
            model.chat.assert_called_once()


def test_trace_transport(monkeypatch):
    import httpx
    import requests
    from langsmith import Client, traceable, tracing_context, utils
    from src.privacy import configure_tracing

    sent = []

    def capture_httpx(self, req):
        sent.append((req.method, req.url.path))
        return httpx.Response(200, json={}, request=req)

    def capture_requests(self, req, **kwargs):
        sent.append((req.method, req.url))
        response = requests.Response()
        response.status_code = 200
        response._content = b"{}"
        response.request = req
        return response

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", capture_httpx)
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", capture_requests)
    monkeypatch.setattr("src.privacy.load_dotenv", lambda *args: None)
    with patch.dict("os.environ", {"LANGSMITH_TRACING_V2": "true"}, clear=True):
        utils.get_env_var.cache_clear()
        assert utils.tracing_is_enabled()  # prime legacy settings before applying policy
        client = Client(api_url="http://127.0.0.1:1", api_key="synthetic",
                        auto_batch_tracing=False, info={"version": "0.8.0"})

        @traceable
        def probe():
            return "synthetic"

        try:
            with tracing_context(client=client):
                configure_tracing()
                assert probe() == "synthetic"
                assert sent == []
                monkeypatch.setenv("QUANTMIND_EXPORT_TRACES", "true")
                configure_tracing()
                assert probe() == "synthetic"
                assert any(verb == "POST" and "/runs" in path for verb, path in sent), sent
        finally:
            client.close()
            utils.get_env_var.cache_clear()


def test_code_scores_are_syntax_only():
    from src.eval.report import MetricsReport

    evaluator = CodeEvaluator()
    for block in ("", "```python\n  \n```", "```python\nif\n```"):
        failed = evaluator.evaluate(block, None)
        assert not failed.passed and failed.score == 0
        assert failed.details["runtime"] == "not evaluated"
    graph = MagicMock()
    graph.invoke.return_value = {"final_response": "```python\nraise RuntimeError()\n```"}
    item = BenchmarkRunner(graph, [evaluator]).run_item(
        _bench_item(scenario="S3", eval_criteria={"requires_code": True}))
    assert item.evals[0].score == 0.5
    assert item.evals[0].details["financial_correctness"] == "not evaluated"
    report = MetricsReport.from_results([item])
    assert report.code_syntax_pass_rate == 1
    assert "execution rate" not in report.to_markdown().lower()
    assert report.to_markdown().count("not evaluated") >= 2
    assert MetricsReport.from_results([]).code_syntax_pass_rate is None


def test_eval_cli_plans_only_in_private_store(tmp_path, monkeypatch, no_execution):
    import json
    from scripts import run_eval
    from langgraph.store.memory import InMemoryStore

    monkeypatch.chdir(tmp_path)
    model = MagicMock()
    model.chat_structured.side_effect = [
        dict(primary_mode="planning", fanout_modes=[], confidence=1, reason="plan"),
        {"goal_text": "isolated plan"},
        {"steps": [{"step_id": "1", "title": "isolated", "description": "test"}]},
        {"overall_score": 1},
    ]
    private = InMemoryStore()
    with patch.object(run_eval, "LLMClient", return_value=model), patch.object(
        run_eval, "load_benchmark", return_value=[_bench_item(eval_criteria={})]
    ), patch.object(run_eval, "InMemoryStore", return_value=private), patch(
        "src.memory.user_memory.get_store", side_effect=AssertionError
    ) as ambient, patch("src.db.base.get_engine", side_effect=AssertionError) as sql, patch(
        "sys.argv", ["run_eval.py"]
    ):
        run_eval.main()
        ambient.assert_not_called()
        sql.assert_not_called()
    assert len(private.search(())) == 1
    assert private.search(())[0].value["goal"] == "isolated plan"
    assert json.loads(next(tmp_path.glob("eval_results*.json")).read_text())[0]["error"] is None
    assert not list(tmp_path.glob("*.sqlite*"))


@pytest.fixture
def permanent_sentinels():
    """Read only pre-seeded fixtures, never provision a persistent schema here."""
    import os
    from sqlalchemy import create_engine, text
    from tests.conftest import checked_test_url

    if os.environ.get("QUANTMIND_TEST_SENTINELS") != "1":
        pytest.skip("Requires pre-seeded disposable PostgreSQL sentinel records")
    engine = create_engine(checked_test_url(os.environ["QUANTMIND_TEST_DATABASE_URL"]))
    tables = ("applications", "research_notes", "ingestion_log")

    def check():
        with engine.connect() as conn:
            for table in tables:
                assert conn.execute(text(f"SELECT marker FROM public.{table}")).scalars().all() == [
                    "phase0-sentinel"
                ]

    try:
        check()
        yield check
        # db_session was requested later, so this runs after transaction rollback.
        check()
    finally:
        engine.dispose()


def test_permanent_records_survive(permanent_sentinels, request):
    from sqlalchemy import text
    from src.db import ApplicationRepo

    session = request.getfixturevalue("db_session")
    for name in ("applications", "research_notes", "ingestion_log"):
        assert session.scalar(text(f"SELECT 'pg_temp.{name}'::regclass = '{name}'::regclass"))
        assert session.scalar(text(f"SELECT count(*) FROM {name}")) == 0
    ApplicationRepo(session).create("fixture", "company", "role")
    session.commit()
    assert session.scalar(text("SELECT count(*) FROM applications")) == 1
    permanent_sentinels()
