"""Unit tests for CodeGen Subgraph (task pack B2)."""

from __future__ import annotations

import inspect
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from src.agents.codegen_agent import compile_codegen_subgraph
from src.config.llm_client import LLMResult
from src.sandbox import SandboxResult, SandboxRunner


def _strategy_spec_raw(**overrides: object) -> dict:
    base = {
        "name": "RSI Mean Reversion",
        "description": "RSI 均值回归策略",
        "framework": "backtrader",
        "parameters": {"rsi_period": 14, "buy_threshold": 30},
        "signal_logic": "Buy when RSI < 30, sell when RSI > 70",
        "asset_class": "equity",
        "timeframe": "daily",
    }
    base.update(overrides)
    return base


def _initial_state(message: str, user_id: str = "test_user") -> dict:
    return {
        "messages": [HumanMessage(content=message)],
        "user_id": user_id,
        "route": None,
        "query_intent": None,
        "retrieved": None,
        "confidence": None,
        "draft_answer": None,
        "verification": None,
        "strategy_spec": None,
        "generated_code": None,
        "sandbox_result": None,
        "final_response": None,
        "citations": None,
        "retry_counts": {},
        "subgraph_outputs": {},
    }


def _sandbox_success(stdout: str = "Final Portfolio Value: 100000.00") -> SandboxResult:
    return SandboxResult(
        success=True,
        phase="output",
        stdout=stdout,
        stderr="",
        exit_code=0,
        timed_out=False,
        error=None,
        error_code=None,
    )


def _sandbox_failure(error: str = "SyntaxError: invalid syntax") -> SandboxResult:
    return SandboxResult(
        success=False,
        phase="syntax",
        stdout="",
        stderr="",
        exit_code=None,
        timed_out=False,
        error=error,
        error_code="SYNTAX_ERROR",
    )


@pytest.fixture
def mock_llm():
    llm = MagicMock()
    llm.chat_structured.return_value = _strategy_spec_raw()
    llm.chat.return_value = LLMResult(
        text="import backtrader as bt\n\nclass MyStrategy(bt.Strategy):\n    pass\nprint('ok')",
        model="deepseek-v4-flash",
        usage={"input_tokens": 10, "output_tokens": 50, "total_tokens": 60},
        latency_ms=500,
    )
    return llm


@pytest.fixture
def mock_sandbox():
    runner = MagicMock(spec=SandboxRunner)
    runner.run.return_value = _sandbox_success()
    return runner


@pytest.fixture
def checkpointer():
    return InMemorySaver()


def test_compile_signature():
    sig = inspect.signature(compile_codegen_subgraph)
    params = list(sig.parameters.keys())
    assert params == ["llm_client", "sandbox_runner", "checkpointer"]
    assert sig.parameters["sandbox_runner"].default is None
    assert sig.parameters["checkpointer"].kind == inspect.Parameter.KEYWORD_ONLY


def test_happy_path_with_interrupt(mock_llm, mock_sandbox, checkpointer):
    graph = compile_codegen_subgraph(mock_llm, mock_sandbox, checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "codegen-happy-1"}}

    r1 = graph.invoke(_initial_state("RSI 均值回归策略"), config)
    interrupts = r1.get("__interrupt__") or []
    assert interrupts, "expected interrupt at confirm_with_user"
    assert interrupts[0].value["name"] == "RSI Mean Reversion"

    edited = {**interrupts[0].value, "parameters": {"rsi_period": 21}}
    r2 = graph.invoke(Command(resume={interrupts[0].id: edited}), config)

    assert r2.get("strategy_spec") == edited
    assert r2.get("generated_code")
    assert r2.get("sandbox_result") is None
    assert r2.get("final_response")

    subgraph = (r2.get("subgraph_outputs") or {}).get("codegen", {})
    assert subgraph.get("mode") == "codegen"
    assert subgraph.get("error") is None
    assert "not been executed or validated" in (subgraph.get("result") or "")

    mock_sandbox.run.assert_not_called()


def test_generate_code_uses_confirmed_spec(mock_llm, mock_sandbox, checkpointer):
    graph = compile_codegen_subgraph(mock_llm, mock_sandbox, checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "codegen-spec-1"}}

    r1 = graph.invoke(_initial_state("RSI strategy"), config)
    intr = r1["__interrupt__"][0]
    edited = {
        **intr.value,
        "signal_logic": "Buy when RSI < 25, sell when RSI > 75",
    }
    graph.invoke(Command(resume={intr.id: edited}), config)

    user_msg = mock_llm.chat.call_args[0][0][1]["content"]
    assert "Buy when RSI < 25" in user_msg


def test_generation_failure_never_executes(mock_llm, mock_sandbox, checkpointer):
    mock_llm.chat.side_effect = RuntimeError("private provider message")
    graph = compile_codegen_subgraph(mock_llm, mock_sandbox, checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "failure"}}
    intr = graph.invoke(_initial_state("Broken strategy"), config)["__interrupt__"][0]
    result = graph.invoke(Command(resume={intr.id: intr.value}), config)
    assert result["subgraph_outputs"]["codegen"]["error"] == "LLM_ERROR"
    assert "LLM_ERROR" in result["final_response"]
    assert "private provider" not in result["final_response"]
    mock_sandbox.run.assert_not_called()


def test_repeated_generation_does_not_retry_execution(mock_llm, mock_sandbox, checkpointer):
    graph = compile_codegen_subgraph(mock_llm, mock_sandbox, checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "retry"}}
    for question in ("strategy", "retry strategy"):
        intr = graph.invoke(_initial_state(question), config)["__interrupt__"][0]
        result = graph.invoke(Command(resume={intr.id: intr.value}), config)
        assert "Display only" in result["final_response"]
    mock_sandbox.run.assert_not_called()


def test_confirm_node_no_side_effects_before_interrupt(mock_llm, mock_sandbox, checkpointer):
    side_effect_calls: list[str] = []

    def fake_side_effect(*_args, **_kwargs):
        side_effect_calls.append("sandbox_run")
        return _sandbox_success()

    mock_sandbox.run.side_effect = fake_side_effect

    with patch("src.agents.codegen_agent.generate_backtest_code") as mock_t3:
        mock_t3.side_effect = lambda **_kw: side_effect_calls.append("generate") or MagicMock(
            ok=True, data={"code": "print('x')"}
        )

        graph = compile_codegen_subgraph(mock_llm, mock_sandbox, checkpointer=checkpointer)
        config = {"configurable": {"thread_id": "codegen-side-effect-1"}}
        r1 = graph.invoke(_initial_state("Side effect check"), config)

        assert r1.get("__interrupt__"), "should pause before generate/sandbox"
        assert side_effect_calls == [], "no T3 or sandbox calls before interrupt resume"

        intr = r1["__interrupt__"][0]
        graph.invoke(Command(resume={intr.id: intr.value}), config)
        assert "generate" in side_effect_calls
        assert "sandbox_run" not in side_effect_calls


def test_parse_strategy_dual_ma_not_rsi(mock_llm):
    """parse_strategy must correctly parse dual-MA crossover, not default to RSI."""
    mock_llm.chat_structured.return_value = {
        "name": "Dual Moving Average Crossover",
        "description": "20-day MA crosses above 60-day MA",
        "framework": "backtrader",
        "parameters": {"fast_period": 20, "slow_period": 60},
        "signal_logic": "Buy when fast MA crosses above slow MA, sell when crosses below",
        "asset_class": None,
        "timeframe": None,
    }
    graph = compile_codegen_subgraph(mock_llm)
    result = graph.invoke(
        _initial_state("Build a dual moving average crossover: buy when 20-day MA crosses above 60-day MA")
    )

    interrupts = result.get("__interrupt__") or []
    assert interrupts, "expected interrupt at confirm_with_user"
    spec = interrupts[0].value

    assert "RSI" not in spec.get("name", "")
    assert "RSI" not in spec.get("signal_logic", "")
    assert spec["parameters"].get("fast_period") == 20
    assert spec["parameters"].get("slow_period") == 60
    assert "MA" in spec.get("signal_logic", "") or "moving average" in spec.get("name", "").lower()

    system_prompt = mock_llm.chat_structured.call_args[0][0][0]["content"]
    assert "FOUR EXAMPLES" in system_prompt
    assert "PARSE WHAT THE USER SAID" in system_prompt
    assert "Walk-forward" in system_prompt


def test_parse_strategy_atr_not_ma(requires_llm):
    """parse_strategy should extract ATR stop loss, not default to MA crossover."""
    from src.config.llm_client import LLMClient

    client = LLMClient()
    subgraph = compile_codegen_subgraph(client)

    result = subgraph.invoke(
        {
            "messages": [HumanMessage(content="ATR-based stop loss with 2x multiplier")],
            "user_id": "test_user",
        }
    )
    interrupts = result.get("__interrupt__") or []
    assert interrupts, "expected interrupt at confirm_with_user"
    spec = interrupts[0].value
    assert "atr" in spec.get("name", "").lower() or "atr" in spec.get("signal_logic", "").lower(), (
        f"Expected ATR strategy, got name={spec.get('name')}, signal_logic={spec.get('signal_logic')}"
    )


def test_parse_strategy_buy_and_hold_not_ma(requires_llm):
    """parse_strategy should extract buy and hold, not default to MA crossover."""
    from src.config.llm_client import LLMClient

    client = LLMClient()
    subgraph = compile_codegen_subgraph(client)

    result = subgraph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="Buy and hold SPY using vectorbt with monthly rebalancing"
                )
            ],
            "user_id": "test_user",
        }
    )
    interrupts = result.get("__interrupt__") or []
    assert interrupts, "expected interrupt at confirm_with_user"
    spec = interrupts[0].value
    name_lower = spec.get("name", "").lower()
    signal_lower = spec.get("signal_logic", "").lower()
    assert ("buy" in name_lower and "hold" in name_lower) or "hold" in signal_lower, (
        f"Expected buy-and-hold, got name={spec.get('name')}"
    )
    assert "ma(" not in signal_lower and "moving average" not in signal_lower, (
        f"Should NOT be MA crossover, got signal_logic={spec.get('signal_logic')}"
    )


def test_parse_strategy_dual_ma_gets_correct_params(requires_llm):
    """When user actually wants MA crossover, params should match."""
    from src.config.llm_client import LLMClient

    client = LLMClient()
    subgraph = compile_codegen_subgraph(client)

    result = subgraph.invoke(
        {
            "messages": [
                HumanMessage(content="Dual moving average 20/60 crossover on daily data")
            ],
            "user_id": "test_user",
        }
    )
    interrupts = result.get("__interrupt__") or []
    assert interrupts, "expected interrupt at confirm_with_user"
    spec = interrupts[0].value
    params = spec.get("parameters") or {}
    assert (
        params.get("ma_fast") == 20
        or params.get("ma_slow") == 60
        or params.get("fast_period") == 20
        or params.get("slow_period") == 60
    ), f"Expected MA(20,60) params, got {params}"


def test_parse_strategy_uses_strong_model():
    """parse_strategy should pass strong_model to chat_structured."""
    mock_llm = MagicMock()
    mock_llm.strong_model = "deepseek-v4-pro"
    mock_llm.chat_structured.return_value = {
        "name": "Test Strategy",
        "description": "test",
        "framework": "backtrader",
        "parameters": {},
        "signal_logic": "test signal",
        "asset_class": None,
        "timeframe": None,
    }

    graph = compile_codegen_subgraph(mock_llm)
    result = graph.invoke(
        {
            "messages": [HumanMessage(content="ATR stop loss strategy")],
            "user_id": "test_user",
        }
    )

    call_kwargs = mock_llm.chat_structured.call_args
    assert call_kwargs is not None, "chat_structured was not called"
    assert call_kwargs[1].get("model") == "deepseek-v4-pro", (
        f"Expected model='deepseek-v4-pro', got {call_kwargs[1].get('model')}"
    )
    assert result.get("__interrupt__"), "expected interrupt at confirm_with_user"
