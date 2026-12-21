# QuantMind source audit

**712d9e3 · 30 June 2026 commit** | [Design baseline](../ARCHITECTURE.md) · [Technology](TECHNOLOGY_REVIEW.md) · [Priorities](../ROADMAP.md)

QuantMind is a research-assistant prototype. Preserve its tested interfaces. The first migration gate is safe handling of user requests. A successful Python process supplies no evidence that simulated trades were feasible or balances correct.

## Verification record

Inspected the default-branch shallow clone, including src, scripts, data, tests, Dockerfile, requirements and README. No history analysis. Static parsing succeeded on 79 Python files. The default Python 3.14 lacked pytest. An isolated Python 3.12 environment with pytest 9.2.0, LangGraph 1.3.5, pandas 3.1.2 and Backtrader 1.9.78.123 collected 119 tests after adding missing imports including FastEmbed. This environment supplemented the manifests, including langchain-openai, Backtrader and pytest-asyncio. It does not establish clean Docker installation.

With service credentials absent and an isolated home, from repository root:

    python -B -m pytest -p no:cacheprovider -q --tb=line --ignore=tests/unit/test_embedding.py -rs

**103 passed, 10 skipped, 6 excluded** in the final selection (9.25 seconds). Seven PostgreSQL cases and three provider-dependent codegen cases skipped. Six embedding cases instantiate real models and were excluded to avoid downloading weights. All five runner tests passed, including a fixed Backtrader example, timeout and import rejection. No live model benchmark, Qdrant integration, database writes, broker connection or image build. README.md:303 overstates what this run can establish.

**Important test precondition** — tests/unit/test_db.py:15–28 creates tables and issues unfiltered deletes during teardown. tests/unit/test_tools.py:30 also creates tables. Use a disposable database and enforce a test-only connection before enabling these fixtures. The audit supplied no database URL.

## Feature register

Verified means the specified narrow check passed. Unverified means source exists without operational evidence. Partial means a material requirement remains unmet.

| Capability | Classification | Evidence and scope |
|---|---|---|
| Streamlit chat and FastAPI response contract | Implemented and verified | tests/unit/test_streamlit.py and test_api.py exercise mocked HTTP or graph paths, including resume. Production startup unverified. |
| Intent classification and merging | Implemented and verified | tests/unit/test_supervisor.py checks mock routes. Actual state delivery fails a separate probe below. |
| Request transfer to research | Broken in probe | src/agents/supervisor.py:83–88 sends an empty input. |
| Planning, interview, profile operations | Implemented and verified | Offline agent and memory tests with substitutes. Durable profiles unverified. |
| Hybrid retrieval and synthesis | Partially implemented | Mocked search and fallback tests pass. No measured relevance or cross-request isolation. |
| arXiv ingestion, production embeddings and model calls | Implemented but unverified | src/ingestion/pipeline.py:251–320 and src/config/llm_client.py:70–209. |
| PostgreSQL notes, applications and ingestion log | Implemented but unverified | src/db/models.py:15–60 and corresponding repositories. Database tests skipped. |
| Code generation and simulation | Partially implemented | Mock generation and fixed-script execution pass. No trusted ledger or generic market selection. |
| Separate Docker sandbox and final code review | Documentation only | README.md:38,58 conflict with the execution path below. |
| Evaluation and tracing | Partially implemented | Offline evaluator tests pass. 120 distinct JSONL IDs across ten scenarios. Trace coverage and quality scores unverified. |
| Multi-market data, strategy registry, experiment store, portfolio, limits, paper and live execution | Documentation only | Design §§6–8 describe targets. No corresponding end-to-end services in src. |

## Workflow findings in priority order

### P0 · Review and execution

src/ui/streamlit_app.py:20–48 posts chat or edited details. src/api/main.py:93–114 invokes the graph synchronously inside async handlers. src/api/models.py defines a confirm_strategy payload. src/agents/codegen_agent.py:108–155 interrupts on the spec, then generates and runs code before displaying it. src/eval/runner.py:33–53 automatically resumes the first interruption. Do not run automated generation benchmarks with execution enabled.

src/sandbox/sandbox_runner.py:34–140 checks syntax and selected imports, reduces environment variables and runs the application interpreter with a timeout and captured output. No per-run filesystem or network isolation or hard memory limit is established here. Containerising the API still shares its permissions with the child. Keep generated output inert pending review. Prefer a validated strategy description and trusted implementation. This narrows supported strategies but removes a major source of risk.

src/tools/generate_backtest_code.py:10–46 mandates daily SPY even for other requests and adds a Backtrader-specific cerebro.run instruction to the VectorBT prompt. Generation failure becomes missing code and then an empty string at codegen_agent.py:123–130. Preserve the original error and reject mismatched datasets before generation. Treat stdout as diagnostics only.

### P0 · Routing and identity

src/api/main.py:57–90 builds four subgraphs with SQLite checkpoints. supervisor.py:51–88 classifies intent, defaults low confidence to research and deduplicates branches. A separate offline probe used the actual compile_parent_graph, a deterministic research router and a compiled AgentState observer in place of research. With tests/unit/test_supervisor.py’s _initial_state("sentinel") and user test_user, the observer received messages=[] and user_id=None. This verifies a fresh graph without a checkpointer. Repeat with production checkpointing before generalising. The mock at test_supervisor.py:54–71 returns a fixed answer regardless of input.

Pass minimal typed request fields to each branch and merge only branch outputs. Assert the original question and identity reach single and simultaneous branches. Bind thread ownership to authenticated identity before shared use. Chat accepts caller IDs and ResumeRequest has no user field. No ownership check was visible in these handlers. Keep local-only until verified. Move blocking graph work off the async event loop before load testing.

### P1 · Research and sources

pipeline.py:251–284 fetches papers, parses PDFs, chunks text, falls back to abstracts on empty extraction and logs per-paper exceptions before continuing. Batch upsert follows. The optional recreate flag at 339–354 is destructive. Record requested, failed, fallback and indexed IDs with content and model versions. Rebuild into a new collection before switching readers.

src/vector_store/qdrant_client_wrapper.py:196–261 combines sparse and dense ranks. src/agents/research_agent.py:129–203 also queries the web during initial retrieval and can query again on low confidence. A fixed web score of 0.45 and a top-score threshold of 0.5 do not establish factual confidence. A nonlocal depth_expanded flag at 103,130,226–240 stays true after expansion in a shared compiled graph. Move it into request state. Test consecutive requests, offline-only mode, unsupported claims and source attribution. Synthesis and verification at 243–372 still need human-labelled evidence checks.

### P1 · Persistence, career scope and operations

planning_agent.py:48–88 parses a goal and calls create_research_plan. interview_agent.py:108 calls generate_interview_questions. The application tracker is a separate tool and SQL repository, with no direct supervisor mode for application CRUD. Inventory prompts, exports, UI, tests and benchmark scenarios before retiring either path. Preserve application records pending retention approval.

SQLite checkpoints, PostgreSQL rows and profile memory have different lifetimes. src/memory/user_memory.py:24–37 falls back to InMemoryStore on broad exceptions. Bookmark and plan reads can return empty lists on error. Show storage health and distinguish missing from unavailable. ResearchNote carries JSONB sources, not dataset or experiment lineage. The presence of IngestionLog does not prove the ingestion CLI records every run.

src/config/llm_client.py:70–183 wraps ChatOpenAI with DeepSeek defaults, usage extraction and structured calls. requirements.txt omits langchain-openai and both prompted simulators. SQLAlchemy and psycopg2 appear in requirements-dev.txt while Dockerfile installs the production list alone. Separate optional capabilities, lock a tested environment and smoke-test API startup. scripts/run_eval.py:20–22 defaults tracing on. Make external traces opt-in and redact content. BenchmarkRunner uses predictable item thread IDs, so isolate checkpoints by run. Separate routing, evidence quality and financial invariants in reports.
