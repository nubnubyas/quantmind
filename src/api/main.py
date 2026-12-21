"""FastAPI integration layer for the QuantMind LangGraph agent."""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
from threading import Lock

from contextlib import asynccontextmanager
from typing import Any

from src.privacy import configure_tracing

configure_tracing()

from fastapi import FastAPI, Request, HTTPException
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from src.agents.codegen_agent import compile_codegen_subgraph
from src.agents.interview_agent import compile_interview_subgraph
from src.agents.planning_agent import compile_planning_subgraph
from src.agents.research_agent import compile_research_subgraph
from src.agents.supervisor import compile_parent_graph
from src.api.models import ChatRequest, ChatResponse, InterruptPayload, ResumeRequest
from src.config.llm_client import LLMClient
from src.memory import UserMemory
from src.vector_store.qdrant_client_wrapper import VectorStore


def _strategy_spec_from_interrupt_value(value: Any) -> dict:
    if isinstance(value, dict) and "strategy_spec" in value:
        return value["strategy_spec"]
    if isinstance(value, dict):
        return value
    return {"value": value}


def _state_to_response(thread_id: str, state: dict) -> ChatResponse:
    interrupts = state.get("__interrupt__", [])
    if interrupts:
        iv = interrupts[0]
        return ChatResponse(
            thread_id=thread_id,
            status="interrupt",
            interrupt=InterruptPayload(
                interrupt_id=iv.id,
                type="confirm_strategy",
                strategy_spec=_strategy_spec_from_interrupt_value(iv.value),
            ),
        )
    return ChatResponse(
        thread_id=thread_id,
        status="ok",
        response=state.get("final_response"),
        citations=state.get("citations") or [],
    )


def create_app(*, graph: CompiledStateGraph | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if graph is not None:
            app.state.graph = graph
            yield
        else:
            with SqliteSaver.from_conn_string(os.getenv("QUANTMIND_CHECKPOINTS", "quantmind_dev.sqlite")) as checkpointer:
                vector_store = VectorStore()
                llm_client = LLMClient()
                memory = UserMemory()

                research = compile_research_subgraph(
                    vector_store, llm_client
                )
                codegen = compile_codegen_subgraph(
                    llm_client
                )
                planning = compile_planning_subgraph(
                    llm_client, memory
                )
                interview = compile_interview_subgraph(
                    llm_client, memory
                )

                app.state.graph = compile_parent_graph(
                    research,
                    codegen,
                    planning,
                    interview,
                    llm_client,
                    checkpointer=checkpointer,
                )
                yield

    app = FastAPI(lifespan=lifespan)

    # One local principal and one worker. Serialize check + resume with graph writes.
    lock = Lock()

    def handle(req: ChatRequest | ResumeRequest, request: Request) -> ChatResponse:
        token = os.getenv("QUANTMIND_LOCAL_TOKEN", "")
        owner = os.getenv("QUANTMIND_LOCAL_USER", "default-user")
        if len(token) < 32 or not token.isascii() or not token.isalnum() or not owner:
            raise HTTPException(503, "Configure a local token and identity")
        supplied = request.headers.get("authorization", "")
        if not hmac.compare_digest(supplied.encode(), f"Bearer {token}".encode()):
            raise HTTPException(401, "Local token required")
        if isinstance(req, ChatRequest) and req.user_id != owner:
            raise HTTPException(403, "Wrong local identity")
        key = hmac.new(token.encode(), f"{len(owner)}:{owner}:{req.thread_id}".encode(),
                       hashlib.sha256).hexdigest()
        config = {"configurable": {"thread_id": f"local-v2-{key}"}}
        compiled = request.app.state.graph
        with lock:
            snapshot = compiled.get_state(config)
            if snapshot.values and snapshot.values.get("user_id") != owner:
                raise HTTPException(403, "Wrong checkpoint owner")
            if isinstance(req, ResumeRequest):
                if not any(iv.id == req.interrupt_id for iv in snapshot.interrupts):
                    raise HTTPException(409, "No matching pending request")
                payload = Command(resume={req.interrupt_id: req.edited_spec})
            else:
                if snapshot.interrupts:
                    raise HTTPException(409, "Resume first or use a new thread")
                payload = {"messages": [HumanMessage(content=req.message)], "user_id": owner}
            try:
                state = compiled.invoke(payload, config=config)
            except Exception as exc:
                logging.getLogger(__name__).error("Graph request failed (%s)", type(exc).__name__)
                raise HTTPException(503, "Request failed. Check local service configuration.") from None
            return _state_to_response(req.thread_id, state)

    @app.post("/chat", response_model=ChatResponse)
    def chat(req: ChatRequest, request: Request) -> ChatResponse:
        return handle(req, request)

    @app.post("/resume", response_model=ChatResponse)
    def resume(req: ResumeRequest, request: Request) -> ChatResponse:
        return handle(req, request)

    return app


app = create_app()
