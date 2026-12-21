"""No network, permanent database or live model needed."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import START, END, StateGraph
from langgraph.types import Command

from src.agents.codegen_agent import compile_codegen_subgraph
from src.agents.research_agent import compile_research_subgraph
from src.agents.state import AgentState
from src.agents.supervisor import compile_parent_graph
from src.api.main import create_app
from src.eval.evaluators import CodeEvaluator
from src.eval.runner import BenchmarkRunner
from src.memory.user_memory import UserMemory
from src.tools.search_web import search_web
from src.vector_store.mock_vector_store import MockVectorStore
from tests.conftest import checked_test_url
from tests.unit.test_runner import _bench_item


def branch(mode):
    def echo(state: AgentState):
        text = state["messages"][-1].content
        assert len(state["messages"]) == 1
        result = f'{mode}:{state["user_id"]}:{text}'
        output = dict(mode=mode, result=result, citations=[], error=None)
        return {"subgraph_outputs": {mode: output}, "user_id": "wrong",
                "draft_answer": "wrong", "final_response": "wrong"}
    builder = StateGraph(AgentState)
    builder.add_node("echo", echo)
    builder.add_edge(START, "echo")
    builder.add_edge("echo", END)
    return builder.compile()


def parent(saver, runner=None):
    router = MagicMock()

    def route(messages, schema):
        q = messages[-1]["content"]
        return dict(primary_mode="codegen" if q == "code" else "research",
                    fanout_modes=["planning"] if q == "both" else [],
                    confidence=1, reason="test")

    router.chat_structured.side_effect = route
    model = MagicMock()
    model.chat_structured.return_value = {"name": "example", "signal_logic": "hold"}
    model.chat.return_value = SimpleNamespace(text="print(123)", model="fake", latency_ms=1)
    return compile_parent_graph(branch("research"), compile_codegen_subgraph(model, runner),
                                branch("planning"), branch("interview"), router,
                                checkpointer=saver)


def request(question, user="alice"):
    return {"messages": [HumanMessage(content=question)], "user_id": user}


def test_branches_and_sqlite_reopen(tmp_path):
    path = str(tmp_path / "graph.sqlite")
    config = {"configurable": {"thread_id": "first"}}
    with SqliteSaver.from_conn_string(path) as saver:
        graph = parent(saver)
        both = graph.invoke(request("both"), config)
        assert set(both["subgraph_outputs"]) == {"planning", "research"}
        for mode in both["subgraph_outputs"]:
            assert f"{mode}:alice:both" in both["final_response"]
        assert both["user_id"] == "alice"
    with SqliteSaver.from_conn_string(path) as saver:
        graph = parent(saver)
        result = graph.invoke(request("second"), config)
        assert result["final_response"] == "research:alice:second"
        assert set(result["subgraph_outputs"]) == {"research"}
        assert [m.content for m in result["messages"]] == ["both", "second"]
        other = graph.invoke(request("third", "bob"), {"configurable": {"thread_id": "other"}})
        assert other["final_response"] == "research:bob:third"


def test_sqlite_resume_and_evaluation_never_run(tmp_path):
    path = str(tmp_path / "resume.sqlite")
    config = {"configurable": {"thread_id": "resume"}}
    runner = MagicMock()
    with SqliteSaver.from_conn_string(path) as saver:
        iv = parent(saver, runner).invoke(request("code"), config)["__interrupt__"][0]
    with SqliteSaver.from_conn_string(path) as saver, patch("src.sandbox.SandboxRunner.run") as run:
        graph = parent(saver, runner)
        state = graph.invoke(Command(resume={iv.id: iv.value}), config)
        assert "not been executed or validated" in state["final_response"]
        assert "print(123)" in state["final_response"]
        item = _bench_item(query="code", eval_criteria={"requires_code": True})
        for _ in range(2):
            result = BenchmarkRunner(graph, [CodeEvaluator(runner)]).run_item(item)
            assert result.error is None
            assert "Display only" in result.response
            assert result.evals[0].score == 0.5
        runner.run.assert_not_called()
        run.assert_not_called()


def test_unique_eval_contexts():
    graph = MagicMock()
    graph.invoke.return_value = {"final_response": "answer"}
    for _ in range(2):
        runner = BenchmarkRunner(graph, [])
        runner.run_all([_bench_item(), _bench_item()])
    ids = [c.kwargs["config"]["configurable"]["thread_id"] for c in graph.invoke.call_args_list]
    assert len(set(ids)) == 4
    assert [c.args[0]["user_id"] for c in graph.invoke.call_args_list] == ids


def test_research_depth_is_per_request(monkeypatch):
    monkeypatch.delenv("QUANTMIND_WEB_SEARCH", raising=False)
    store = MockVectorStore()
    calls = {}
    original = store.search

    def search(query, collection, spec):
        calls.setdefault(query, []).append(spec.top_k)
        return original(query, collection, spec)[:1]

    store.search = search
    model = MagicMock()
    model.chat_structured.side_effect = lambda messages, schema: dict(
        keywords=[messages[-1]["content"]], domain="test", intent="test",
        answers_question=True, claims_grounded=True, no_hallucination=True,
        uncertainty_stated=True, score=1)
    model.chat.return_value.text = "answer"
    graph = compile_research_subgraph(store, model)
    graph.invoke(request("first"))
    graph.invoke(request("second"))
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(graph.invoke, [request("third"), request("fourth")]))
    assert calls == {q: [5, 10] for q in ("first", "second", "third", "fourth")}


@pytest.mark.anyio
async def test_local_access_and_resume(monkeypatch, tmp_path):
    token = "a" * 40
    monkeypatch.setenv("QUANTMIND_LOCAL_TOKEN", token)
    monkeypatch.setenv("QUANTMIND_LOCAL_USER", "alice")
    payload = dict(thread_id="thread", user_id="alice", message="code")
    with SqliteSaver.from_conn_string(str(tmp_path / "api.sqlite")) as saver:
        app = create_app(graph=parent(saver))
        async with app.router.lifespan_context(app), AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            assert (await client.post("/chat", json=payload)).status_code == 401
            client.headers["authorization"] = "Bearer " + token
            assert (await client.post("/chat", json={**payload, "user_id": "bob"})).status_code == 403
            iv = (await client.post("/chat", json=payload)).json()["interrupt"]
            resume = dict(thread_id="thread", interrupt_id=iv["interrupt_id"],
                          edited_spec=iv["strategy_spec"])
            assert (await client.post("/chat", json=payload)).status_code == 409
            monkeypatch.setenv("QUANTMIND_LOCAL_USER", "bob")
            assert (await client.post("/resume", json=resume)).status_code == 409
            monkeypatch.setenv("QUANTMIND_LOCAL_USER", "alice")
            client.headers["authorization"] = "Bearer wrong"
            assert (await client.post("/resume", json=resume)).status_code == 401
            client.headers["authorization"] = "Bearer " + token
            assert (await client.post("/resume", json=resume)).status_code == 200
            assert (await client.post("/resume", json=resume)).status_code == 409


@pytest.mark.parametrize("url", [
    "postgresql://quantmind_test@127.0.0.1/quantmind",
    "postgresql://admin@127.0.0.1/quantmind_test",
    "postgresql://quantmind_test@remote/quantmind_test",
    "postgresql://quantmind_test@127.0.0.1/quantmind_test?host=remote",
    "sqlite:///app.db",
])
def test_database_guard(url):
    with pytest.raises(ValueError):
        checked_test_url(url)


def test_storage_unavailable():
    store = MagicMock()
    store.search.side_effect = OSError("unavailable")
    memory = UserMemory(store)
    for read in (memory.list_bookmarks, memory.get_research_plans):
        with pytest.raises(RuntimeError, match="storage unavailable"):
            read("alice")


def test_web_private_by_default(monkeypatch):
    monkeypatch.delenv("QUANTMIND_WEB_SEARCH", raising=False)
    with patch("duckduckgo_search.DDGS") as client:
        assert search_web("private").error_code == "DISABLED"
        client.assert_not_called()


@pytest.mark.anyio
async def test_real_startup(monkeypatch, tmp_path):
    monkeypatch.setenv("QUANTMIND_CHECKPOINTS", str(tmp_path / "startup.sqlite"))
    monkeypatch.delenv("QUANTMIND_LOCAL_TOKEN", raising=False)
    app = create_app()
    async with app.router.lifespan_context(app), AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get("/openapi.json")).status_code == 200
        assert (await client.post("/chat", json=dict(thread_id="t", user_id="a", message="m"))).status_code == 503


def test_tracing_requires_explicit_opt_in(monkeypatch):
    import os
    from src.privacy import configure_tracing
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.delenv("QUANTMIND_EXPORT_TRACES", raising=False)
    with patch("src.privacy.load_dotenv"), patch.dict(os.environ):
        configure_tracing()
        assert os.environ["LANGSMITH_TRACING"] == "false"
        assert os.environ["LANGCHAIN_TRACING_V2"] == "false"
        os.environ["QUANTMIND_EXPORT_TRACES"] = "true"
        configure_tracing()
        assert os.environ["LANGSMITH_TRACING"] == "true"


def test_test_database_driver():
    url = checked_test_url("postgresql://quantmind_test@127.0.0.1/quantmind_test")
    assert url.drivername == "postgresql+psycopg2"


def test_concurrent_plans_do_not_share_goals():
    from threading import Barrier
    from src.agents.planning_agent import compile_planning_subgraph

    waiting = Barrier(2)
    model = MagicMock()
    model.chat_structured.side_effect = lambda messages, schema: {
        "goal_text": messages[-1]["content"]
    }

    def plan(goal, user_id, **kwargs):
        waiting.wait(timeout=5)
        return SimpleNamespace(ok=True, data={"steps": [{"title": goal + user_id}]})

    graph = compile_planning_subgraph(model)
    with patch("src.agents.planning_agent.create_research_plan", side_effect=plan):
        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(graph.invoke, [request("A", "alice"), request("B", "bob")])
    assert "Aalice" in a["final_response"] and "Bbob" in b["final_response"]


def test_absent_provider_key_does_not_inherit_another_provider(monkeypatch):
    from src.config.llm_client import LLMClient
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated")
    with pytest.raises(RuntimeError, match="Explicit model credentials"):
        LLMClient().chat([])
