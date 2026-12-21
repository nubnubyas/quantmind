# Phase 0 implementation report · 21 December 2026

## Executive summary

**Ready for independent local review.** The Phase 0 safety and reliability checks passed for the single-user Python deployment. Of 136 collected cases, 132 passed in a clean environment and four skipped. The optional fixed Backtrader example passed separately, leaving three live model tests unverified. No final failures. Docker image verification is blocked by an unavailable daemon. Live Qdrant search, remote inference, trace export, external web search, full paper ingestion and benchmark quality remain unverified. This does not establish production readiness.

Baseline was 712d9e3, with docs/ already untracked. The checkout had no repository AGENTS.md. Reviewed architecture, roadmap and both audits before changes. Reconfirmed empty Send payloads, captured state, automatic resume, runner invocation, permissive thread handling, database teardown deletes and default trace export in source. Changes and tests used a private temporary working copy without the user's .env. Only the listed files are transferred. Historical audits describe the pre-change snapshot.

## Acceptance and evidence

### 1 · Generated-code safety — passed

The old graph approved a description then executed a later model response. In src/agents/codegen_agent.py the only path is now parse → interrupt → generate → END. No execution edge, retry runner or runner construction remains. Legacy injection arguments are inert. Generation failures carry an error category and safe exception class or an empty-response error. The UI and returned text warn that execution and validation have not occurred. src/eval/evaluators.py ignores historical sandbox success and scores syntax alone. Auto-resume still generates text.

tests/unit/test_codegen_agent.py replaces two obsolete execution-retry expectations with failed generation and repeat-request checks. The original interrupt checks now require zero calls. test_phase0.py covers fresh SQLite graph reconstruction, actual resume and two evaluation runs with both injected and patched runners. No generated script was run. test_sandbox.py still exercises the isolated test fixture code path with trusted static examples. The subprocess helper remains unsafe for untrusted input and is disconnected from user workflows.

### 2 · Routing and state — passed

Send took the supplied empty dictionary as input. Returning entire state also allowed cross-branch writes and cumulative answers. src/agents/supervisor.py now supplies each branch a copied latest message, server-assigned user and route. The wrapper returns only that mode’s subgraph output. The router resets turn-specific outputs, draft, citations and final response. The parent keeps history, and composes citations from current branches. Children inherit parent checkpointing. The external JSON fields are unchanged. History is retained for continuity but the branch input is deliberately one question.

The compiled echo probes derive answers from actual inputs and try to overwrite user and draft fields. Tests verify single and parallel branches, different users, SQLite reopen, repeated threads, removal of stale answers and confirmation across a restart. Provider behaviour is simulated. No claim is made about live classification accuracy.

### 3 · Request isolation — passed

src/agents/research_agent.py resets depth, retries and citations at parse time and advances depth in graph state. A forced shallow result produced retrieval limits [5, 10] independently on four calls including two concurrent calls. Inspection also found shared scratch dictionaries in planning and interview. Both now use per-invocation branch_context. A barrier test overlaps two plans and verifies their respective owners and goals. Interview paths have existing unit coverage. Shared model and vector clients still cache resources. Demo-only failure simulation remains stateful when explicitly requested.

### 4 · Ownership and persistence — passed within the local boundary

src/api/main.py rejects missing configuration, wrong bearer credentials, mismatched owner labels and absent or stale interrupt IDs. Checkpoint keys bind server owner and thread to the secret. A process lock covers lookup and invocation, limiting throughput to one active request. Thread IDs and request user IDs are not authentication. Streamlit is trusted by the API and must run only on a personal loopback interface. Anyone with access to the UI can use the local principal. No multi-user authentication was built. Prior namespaces are left intact. Changing the credential prevents reuse of prior conversations. There is no automatic conversion or recovery.

src/memory/user_memory.py falls back to volatile memory without a configured store. Failed reads raise rather than returning empty collections. tests/conftest.py uses a separate explicit URL, loopback and role checks, server identity verification, pg_temp-only search path, temporary table copies and rollback. Both blanket-delete fixtures were removed. The seven database cases passed against a new PostgreSQL 14.19 cluster. Five invalid URL cases and the explicit driver selection passed. No application database, schema, records or migration were touched.

### 5 · Installation and startup — passed locally, Docker blocked

Supported environment tested on macOS 14.5 arm64, CPython 3.12.12, pytest 9.2.0, FastAPI 0.168.3, Uvicorn 0.58.0, LangGraph 1.3.5, SQLite checkpointer 3.2.0, FastEmbed 0.10.0, SQLAlchemy 2.1.10 and psycopg2-binary 2.9.13. requirements.lock captures the tested resolution as constraints. A second environment installed from those constraints and passed pip check. Both installs included development dependencies. No independent Linux production-only install was verified.

Declared runtime imports including the provider bridge, server, Pydantic, NumPy, SQL dependencies and LangSmith client. Removed unused yfinance, moved pytest to the development list and kept httpx for API testing. Web search is optional at runtime. No candidate simulator was added. Dockerfile uses Python 3.12 and the constrained runtime installation. Compose publishes to loopback. The build context excludes local environment and checkpoint files. Rebuild and verify on Docker before relying on container deployment.

### 6 · Privacy and evaluation — passed locally

src/privacy.py requires QUANTMIND_EXPORT_TRACES=true even if old tracing defaults are present. The API, evaluation and demo respect opt-in. The legacy tracing spike also checks consent. Web search requires QUANTMIND_WEB_SEARCH=true. Explicit provider credentials are required to send model requests. Local error diagnostics retain types and codes. Separate UUIDs identify each run and invocation, including duplicate benchmark items. Each evaluation CLI run starts a fresh in-memory checkpointer and unique default report paths. Explicit output paths can overwrite existing files. Traces, provider prompts, web queries and local reports may contain private content. No remote privacy guarantees were tested.

## Test ledger

| Check | Result |
|---|---|
| Full development suite | 132 passed, 4 skipped, 0 failed, 0 excluded in 7.64 s |
| Of those passes | 102 other tests, 17 Phase 0 cases, 7 temporary PostgreSQL cases, 6 actual embedding tests |
| Compiled and security checks, overlapping above | Branch merging, SQLite restart, resume, evaluation, depth concurrency, concurrent plans, local authorisation, storage failure, tracing, web opt-in and credential isolation passed |
| Separate legacy comparison | 1 passed using pre-existing Backtrader 1.9.78.123. No new framework installed |
| Remaining skips | Three DeepSeek parser cases for ATR, buy-and-hold and dual MA. No service key provided |
| Startup | Real FastAPI lifespan and OpenAPI passed. Uvicorn served /openapi.json on loopback. Streamlit AppTest rendered one chat input and no exceptions |
| Container | Compose configuration validated. Docker daemon socket absent, image build and container startup unverified |

**Intermediate problems.** The initial selected run passed 102, skipped 10 and deselected the legacy script, with six embedding tests omitted. The first dedicated run passed 12 and failed real startup because VectorStore eagerly downloaded weights. Startup now uses FastEmbed model metadata and retains dimension checks at use time. Downloading the test models separately enabled six actual embedding passes. The first full database attempt had 121 passes, 3 skips, 1 deselection and 7 setup errors because SQLAlchemy selected psycopg instead of the installed psycopg2. src/db/base.py now selects the declared driver for plain PostgreSQL URLs. The focused database and tools rerun passed all 16. Initial shared memory allocation and loopback binding were restricted. Both checks succeeded with local permissions. The ingestion import warns that the fitz alias is deprecated. No unrelated upgrade was made.

### Commands and environment

Executed in a disposable source copy. The first constraints file came from the prior audit environment, excluding Backtrader. No secrets were copied. The following are the installation and verification commands, with temporary wrapper bodies below. A blank environment prevents accidental use of provider keys. The temporary database password is represented only by its shell variable.

```sh
/private/tmp/quant-audit-712d9e3/bin/python -m pip freeze 2>/dev/null | grep -vi backtrader > constraints
python3.12 -m venv clean
clean/bin/python -m pip install -q -c constraints -r requirements-dev.txt
clean/bin/python -m pip check
clean/bin/python -m pip freeze 2>/dev/null > requirements.lock
python3.12 -m venv replay
replay/bin/python -m pip install -q -c requirements.lock -r requirements-dev.txt
replay/bin/python -m pip check
mkdir -p home
env -i HOME=$PWD/home PATH=$PWD/clean/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider --ignore=tests/unit/test_embedding.py --deselect=tests/unit/test_sandbox.py::test_backtrader_execution --tb=short -rs
env -i HOME=$PWD/home PATH=$PWD/clean/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider --ignore=tests/unit/test_embedding.py --deselect=tests/unit/test_sandbox.py::test_backtrader_execution --tb=short -rs tests/unit/test_phase0.py
env -i HOME=$PWD/home PATH=$PWD/clean/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 FASTEMBED_CACHE_PATH=$PWD/home/models python -m pytest -q -p no:cacheprovider tests/unit/test_embedding.py --tb=short -x
env -i HOME=$PWD/home PATH=/private/tmp/quant-audit-712d9e3/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider tests/unit/test_sandbox.py::test_backtrader_execution
env -i HOME=$PWD/home PATH=$PWD/clean/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python scripts/run_eval.py --help
env -i HOME=$PWD/home PATH=$PWD/clean/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python -c 'import src.api.main, src.ingestion.pipeline, src.ui.streamlit_app, src.eval.runner; print("imports OK")'
env -i HOME=$PWD/home PATH=$PWD/clean/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python - <<'PY'
from streamlit.testing.v1 import AppTest
ui=AppTest.from_file("src/ui/streamlit_app.py").run(timeout=20)
print("UI errors",len(ui.exception),"chat inputs",len(ui.chat_input))
assert not ui.exception and len(ui.chat_input)==1
PY
docker info --format '{{.ServerVersion}}'
docker build -t quantmind-phase0 - < Dockerfile
QUANTMIND_LOCAL_TOKEN=check DEEPSEEK_API_KEY=dummy docker compose config --quiet
```

The Docker invocation only probed daemon availability. A real build requires the repository context via docker compose build api. The temporary harness ran bash smoke and bash pgcheck. Use a fresh private directory for these checks. Never reuse an existing cluster. The first suite used the same command with --deselect=tests/unit/test_sandbox.py::test_backtrader_execution. The focused rerun substituted tests/unit/test_db.py tests/unit/test_tools.py for that flag and wrote db.xml.

```sh
set -eu
env -i HOME=$PWD/home PATH=$PWD/replay/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 QUANTMIND_CHECKPOINTS=$PWD/home/smoke.sqlite python -m uvicorn src.api.main:app --host 127.0.0.1 --port 58432 --no-access-log > smoke.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
for i in {1..40}; do
  kill -0 "$pid" || exit 1
  if curl -fs --noproxy '*' http://127.0.0.1:58432/openapi.json | grep -q '"/resume"'; then echo 'API ready'; exit 0; fi
  sleep 0.5
done
exit 1

# Separate shell for database and test suite
umask 077
clean/bin/python -c 'import secrets;print(secrets.token_hex(32))' > pgpass
set -eu
umask 077
export LC_ALL=C
if [ ! -d "$PWD/disposable" ]; then
  initdb -D "$PWD/disposable" --locale=C -E UTF8 --auth-local=trust --auth-host=scram-sha-256 --pwfile=pgpass -U qadmin > init.log
fi
pg_ctl -D "$PWD/disposable" -l "$PWD/postgres.log" -o "-k $PWD -h 127.0.0.1 -p 58431" -w start
trap 'pg_ctl -D "$PWD/disposable" -m fast -w stop' EXIT
pw=$(cat pgpass)
if [ ! -f ready ]; then
 printf "CREATE ROLE quantmind_test LOGIN PASSWORD '%s';\nCREATE DATABASE quantmind_test;\n" "$pw" | psql -X -v ON_ERROR_STOP=1 -h "$PWD" -p 58431 -U qadmin postgres
 touch ready
fi
env -i HOME=$PWD/home PATH=$PWD/replay/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 FASTEMBED_CACHE_PATH=$PWD/home/models HF_HUB_OFFLINE=1 QUANTMIND_TEST_DATABASE_URL="postgresql://quantmind_test:$pw@127.0.0.1:58431/quantmind_test" python -m pytest -p no:cacheprovider -q --tb=short -rs --junitxml=results.xml > suite.log 2>&1
```

## Decisions and readiness

[ADRs 001–004](../adr/001-direction.md) record the accepted market scope, independent numerical execution, display-only generation and incremental delivery. Targeted additions beyond the initial findings include isolating interview and plan state, explicit web consent and guarding legacy tracing settings. The local bearer secret and serialized API trade throughput and effortless token rotation for a small ownership boundary. No new service or database schema is required.

**Recommendation** — Review the local-only boundary, credential rotation, data retention and Phase 0 changes independently. Once approved, a separate deterministic synthetic CLI slice can proceed without a model or Docker. Use the [hand-reconciled case](../ROADMAP.md) before real datasets. Provider, venue, broker, exact schemas, future engine and career data retention remain open. No simulator, market integration, trades, career removals or QuantLearning changes occurred. No commits or pushes.

## Working tree

Compared with the starting local checkout. Git also sees the previously untracked architecture, roadmap and two historical audits as untracked. The audits are unchanged. No files removed or staged.

### Added

- `.dockerignore`
- `.streamlit/config.toml`
- `docs/adr/001-direction.md`
- `docs/adr/002-boundary.md`
- `docs/adr/003-display.md`
- `docs/adr/004-increments.md`
- `docs/reports/PHASE_0_REPORT.md`
- `requirements.lock`
- `src/privacy.py`
- `tests/unit/test_phase0.py`

### Modified

- `.env.example`
- `Dockerfile`
- `README.md`
- `docker-compose.yml`
- `docs/ARCHITECTURE.md`
- `docs/ROADMAP.md`
- `requirements-dev.txt`
- `requirements.txt`
- `scripts/run_eval.py`
- `scripts/run_research_demo.py`
- `spikes/spike3_langsmith.py`
- `src/agents/codegen_agent.py`
- `src/agents/interview_agent.py`
- `src/agents/planning_agent.py`
- `src/agents/research_agent.py`
- `src/agents/state.py`
- `src/agents/supervisor.py`
- `src/api/main.py`
- `src/config/llm_client.py`
- `src/db/base.py`
- `src/eval/evaluators.py`
- `src/eval/runner.py`
- `src/ingestion/pipeline.py`
- `src/memory/user_memory.py`
- `src/tools/generate_backtest_code.py`
- `src/tools/search_web.py`
- `src/ui/streamlit_app.py`
- `src/vector_store/qdrant_client_wrapper.py`
- `tests/conftest.py`
- `tests/unit/test_api.py`
- `tests/unit/test_codegen_agent.py`
- `tests/unit/test_db.py`
- `tests/unit/test_evaluators.py`
- `tests/unit/test_runner.py`
- `tests/unit/test_sandbox.py`
- `tests/unit/test_search_web.py`
- `tests/unit/test_tools.py`

### Final checkout verification

All 47 added or modified files matched the tested working copy before this verification note. Git listed 35 modified tracked files and 14 untracked files, including the four previously untracked documents. No staged changes. With D set to the temporary root, the following checkout rerun passed all 17 Phase 0 cases in 2.49 seconds. These cases are already counted above.

```sh
D=$PWD
cd ~/NUS/quantstudy/quantmind
env -i HOME=$D/home PATH=$D/replay/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python -m pytest -p no:cacheprovider -q tests/unit/test_phase0.py --tb=short
git diff --check
git diff --cached --stat
git status --short -uall
git log -1 --oneline
```

## Independent review follow-up

**Baseline** — review/quantmind-phase-0 at 30b0aa0. This section supersedes the earlier verification totals and code metric description. Changes remain local pending review. The earlier results above describe the original implementation.

**Result** — 139 passed, 4 skipped, 0 failed, 0 deselected in 19.67 s. The fixed Backtrader example passed in a separate existing environment, leaving three credential-dependent parser tests unverified. Seven new tests are in tests/unit/test_followup.py. No quantitative infrastructure, new agents, authentication redesign, application DB migration, trading, QuantLearning changes, commits, pushes or merges.

| Review question | Classification | Decision and evidence |
|---|---|---|
| Does empty retrieval loop? | Disproved | The compiled baseline exited in six nodes. The original condition was unreachable for empty results. |
| Can a decline depend on another model call? | Fixed | A deterministic bilingual message replaces the extra provider request. An empty depth input now declines defensively. Fan-out keeps the decline visible. |
| Does generated code reach a runner? | Disproved for inspected workflows | Source inventory and fail-on-call probes found zero runner calls and zero child process launches. Direct developer helpers remain capable of executing arbitrary strings. |
| Are fan-out restart and race tests missing? | Fixed | A durable journal, reopened SQLite checkpoint and overlapping HTTP requests cover the gap. Baseline passed without a lock change. |
| Are permanent rows protected? | Confirmed | Three independent public tables retained their sentinel rows across temporary fixture writes, a session commit and teardown. |
| Does the evaluation CLI write to application memory? | Disproved for the default graph | No persistent memory store was wired in the original CLI. Explicitly injected a fresh volatile store to remove dependence on ambient context. |
| Does credential rotation hide history? | Accepted limitation | The regression reproduces the old pending confirmation becoming unreachable. No migration or deletion. |
| Does the code metric measure execution? | Fixed | The old label was misleading. The score and aggregate now describe syntax only. Runtime and financial correctness are explicitly unevaluated. |
| Are images mutable? | Fixed | Pinned three Docker Hub manifest digests. Compose configuration passes. |
| Can the image start? | Blocked | Docker Desktop daemon unavailable. No image build, startup or container integration result. |
| Does tracing default off at the transport? | Confirmed | The real LangSmith SDK produced zero intercepted requests with export off and a run POST in the explicit opt-in control. Cached legacy environment lookups are cleared. |

### Reproduction and coverage

**Retrieval.** The first test ran against the original compiled graph with a store returning [] on every search, the actual web tool disabled, and only the intent and response provider simulated. The recorded sequence was parse_query → hybrid_search → check_confidence → web_search → check_web_results → graceful_decline. One vector call and zero DuckDuckGo client constructions. In src/agents/research_agent.py:186–218 empty hits yield confidence 0, below 0.5. With no fallback hits, route_after_web selects decline before decide_depth. The graph edges at the end of compile_research_subgraph terminate there. The regression imposes a recursion limit of 10 and now disallows the second model call. A nonempty shallow response still allows a single depth expansion per request, separately from verification retries. src/agents/supervisor.py:102–115 includes low-confidence messages in mixed responses.

**Checkpointing.** test_interrupted_fanout_and_reopen runs a real compiled parent and codegen branch with a fake model and a compiled sibling performing a deliberately non-idempotent insert into a separate SQLite journal. The write committed before the interruption. After closing and reopening the checkpointer and recompiling, the original interrupt resumed, both outputs appeared once, and the journal still had one row. The parser and generator each ran once. A separate automatic evaluation produced exactly one more row. This verifies a completed sibling’s replay semantics, not general exactly-once delivery if a process crashes between a write and checkpoint commit.

test_same_thread_chat_and_resume exercises src/api/main.py:102–137. An active confirmation rejects new chat. A temporarily changed token cannot resume that confirmation. With the original synthetic test token restored, a controlled slow generation overlaps duplicate resume and new chat. The first resume completes, the stale request returns 409 and the next turn obtains a distinct interrupt. Two journal rows and one generation remain. This supports the existing single-process lock. No cross-worker guarantee. Token rotation changes the keyed namespace and leaves plaintext checkpoint data behind. Accept a fresh start for now. Separate stable namespace material would require key management and a deliberate conversion path. See [rotation notes](../../README.md#phase-0-review-notes).

**Database and evaluation.** The PostgreSQL test reads public.applications, public.research_notes and public.ingestion_log from an independent connection before and after the real db_session fixture, plus during a session commit. It verifies that unqualified table names resolve to pg_temp, inserts one application through ApplicationRepo and reads it back. The test role has only SELECT on the public sentinels. No persistent data is created by the test fixture itself. Sentinel provisioning below belongs exclusively to the throwaway cluster.

scripts/run_eval.py:79–106 uses a fresh in-memory SQLite saver and an explicit InMemoryStore. Planning writes via src/tools/create_research_plan.py:35–50 and UserMemory.store_research_plan. Interview reads the supplied store. The research branch uses VectorStore.search and collection existence checks, without invoking ingestion or upsert. track_application can use SQL but is not routed by any of the four evaluation branches. test_eval_cli_plans_only_in_private_store runs the actual CLI main with synthetic model responses and benchmark input. One plan appeared only in the injected memory store. There were no ambient store or application engine calls and no SQLite files. The CLI still writes reports, can read configured Qdrant, may cache model files and calls the configured model provider. BenchmarkRunner accepts an arbitrary graph and cannot isolate side effects of a custom caller-supplied graph. Never pass a production graph to a benchmark.

**Scoring.** src/eval/evaluators.py:126–155 awards 0.5 for at least one extracted Python block with all blocks nonempty and AST-parseable, otherwise 0. The number is a rubric weight. A block that raises at runtime still passes parsing. src/eval/report.py now reports code_syntax_pass_rate over all code checks, null if absent. Consumers of code_exec_rate must migrate. Per-item details and aggregates report runtime and financial correctness as not evaluated. Other judge scores are model opinions.

**Tracing.** test_trace_transport primes LangSmith’s cached legacy opt-in, applies src/privacy.py and uses a traceable synthetic call, synchronous SDK client, dummy credential and patched HTTPX and Requests transports. Both controls use the same client. No trace is sent to a real service. This tests the installed SDK and default policy, excluding deliberate programmatic overrides, third-party telemetry and live ingestion.

### Execution inventory

Baseline scan covered all 81 tracked Python files, two shell scripts, Dockerfile, Compose and text references. Git searches were cross-checked against Python AST call targets, excluding strings and comments. New tests use mocks and fixed synthetic inputs.

| Path | Reachability |
|---|---|
| src/sandbox/sandbox_runner.py:65–108 | SandboxRunner.run calls subprocess.run at 101. The only actual constructor was tests/unit/test_sandbox.py:58. Lines 62,72,80,88,96 use fixed import rejection, Backtrader, syntax, empty-output and timeout fixtures. No application caller. |
| spikes/spike4_sandbox.py:106–150 | Independent developer helper runs a child interpreter at 137. The calls at 164,175,244,306 use fixed examples. This is not a secure sandbox. Never provide untrusted input. |
| src/agents/codegen_agent.py:30–138 | Legacy runner parameter unused. Parse → confirm → generate → END. src/tools/generate_backtest_code.py returns text. The UI renders it. No execution or execution retry node. Environment, chat and resume do not switch on a runner. |
| src/eval/evaluators.py and runner.py | Compatibility runner is discarded. Automatic resume uses the same graph. Only ast.parse examines the Python text. The evaluation CLI has no runner. |
| src/sandbox/__init__.py, src/tools/__init__.py, src/agents/state.py | Exports, types and data fields only. Tests in test_codegen_agent.py and test_phase0.py use spies, test_tools.py uses a model substitute. |
| spikes/spike1_langgraph.py:131–167, spike2_qdrant_hybrid.py, spike3_langsmith.py:118–127 | A sample string is printed, a separate vector-store experiment writes its own fixtures, and a syntax demo parses a fixed string. No dynamic Python execution of generated answers. |
| scripts/generate_benchmark_v1.py, ingest_papers.py, run_research_demo.py, dev-setup.sh, run-tests.sh | Dataset text, index writes, research demo, infrastructure setup and pytest launch respectively. Shell commands do not take generated code. Docker entrypoint runs Uvicorn. |

No direct built-in exec, eval, dynamic Python compile, runpy, shell execution of generated artifacts or dynamic import of generated answers was found. Other compile calls build graphs or regexes. This is a scoped source and behavioural finding, not a proof about arbitrary future plugins or direct manual invocation.

### Corrective verification commands

Used a fresh git archive of 30b0aa0 plus the local edits, macOS arm64, Python 3.12.12, pytest 9.2.0, LangGraph 1.3.5, LangSmith 0.18.0 and PostgreSQL 14.19. Commands below are from the temporary copy unless indicated. The first single test captured the original node trace before hardening. Three baseline tests passed including restart and concurrency. Six offline follow-up tests passed after the changes. The full suite added the database sentinel case. All three skipped provider tests require DEEPSEEK_API_KEY. The optional Backtrader example ran separately without installing a candidate framework.

```sh
# Original checkout
git status -sb
git log -1 --oneline
git grep -nE 'SandboxRunner|subprocess|exec\(|eval\(|__import__|runpy|os\.system|popen|execfile|importlib|generated_code|generate_backtest_code|code_exec_rate' -- '*.py'
git grep -nE 'get_session\(|get_engine\(|\.upsert\(|\.delete\(|\.put\(' -- src
# Temporary copy
python3.12 -m venv v
v/bin/python -m pip install -q -c requirements.lock -r requirements-dev.txt
v/bin/python -m pip check
mkdir home
env -i HOME=$PWD/home PATH=$PWD/v/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -s tests/unit/test_followup.py
env -i HOME=$PWD/home PATH=$PWD/v/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python -m pytest -q --tb=short tests/unit/test_followup.py
env -i HOME=$PWD/home PATH=$PWD/v/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python -m pytest -q tests/unit/test_followup.py --tb=short
env -i HOME=$PWD/home PATH=/private/tmp/quant-audit-712d9e3/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider tests/unit/test_sandbox.py::test_backtrader_execution
docker info --format '{{.ServerVersion}}'
QUANTMIND_LOCAL_TOKEN=check DEEPSEEK_API_KEY=dummy docker compose config --quiet
QUANTMIND_LOCAL_TOKEN=check DEEPSEEK_API_KEY=dummy docker compose build api
```

Docker Hub registry manifest HEAD requests resolved python:3.12-slim, postgres:16 and qdrant/qdrant:latest to the immutable digests recorded in Dockerfile and docker-compose.yml. The first build could not update builder metadata. With that restriction lifted, Docker reported the daemon unavailable. No container ran.

A separate guarded run passed 27 and skipped three provider tests. Both counts below were zero. The temporary guard.py ran with the same clean environment via `env -i HOME=$PWD/home PATH=$PWD/v/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 python guard.py`.

```python
import pytest
from unittest.mock import patch
with patch("subprocess.Popen", side_effect=AssertionError) as process, patch("src.sandbox.SandboxRunner.run",side_effect=AssertionError) as runner:
    rc = pytest.main(["-p","no:cacheprovider","-q","tests/unit/test_codegen_agent.py","tests/unit/test_runner.py","tests/unit/test_api.py","tests/unit/test_evaluators.py","tests/unit/test_streamlit.py"])
    runner.assert_not_called()
    process.assert_not_called()
    print("Runner calls", runner.call_count,"process starts",process.call_count)
    raise SystemExit(rc)

```

The full suite ran via bash pgcheck. The temporary harness below requires a fresh, owner-only working directory, an unused loopback port and no existing database. The temporary credential stays out of the repository. The cluster stopped on exit.

```sh
umask 077
test -f pgpass || v/bin/python -c 'import secrets;print(secrets.token_hex(32))' > pgpass
set -eu
umask 077
export LC_ALL=C
if [ ! -d "$PWD/disposable" ]; then
  initdb -D "$PWD/disposable" --locale=C -E UTF8 --auth-local=trust --auth-host=scram-sha-256 --pwfile=pgpass -U qadmin > init.log
fi
pg_ctl -D "$PWD/disposable" -l "$PWD/postgres.log" -o "-k $PWD -h 127.0.0.1 -p 58437" -w start
trap 'pg_ctl -D "$PWD/disposable" -m fast -w stop' EXIT
pw=$(cat pgpass)
if [ ! -f ready ]; then
 printf "CREATE ROLE quantmind_test LOGIN PASSWORD '%s';\nCREATE DATABASE quantmind_test;\n" "$pw" | psql -X -v ON_ERROR_STOP=1 -h "$PWD" -p 58437 -U qadmin postgres
 for name in applications research_notes ingestion_log; do
   psql -X -v ON_ERROR_STOP=1 -h "$PWD" -p 58437 -U qadmin quantmind_test -c "CREATE TABLE public.$name(marker text); INSERT INTO public.$name VALUES ('phase0-sentinel'); GRANT SELECT ON public.$name TO quantmind_test;"
 done
 touch ready
fi
env -i HOME=$PWD/home PATH=$PWD/v/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 FASTEMBED_CACHE_PATH=$PWD/home/models QUANTMIND_TEST_SENTINELS=1 QUANTMIND_TEST_DATABASE_URL="postgresql://quantmind_test:$pw@127.0.0.1:58437/quantmind_test" python -m pytest -p no:cacheprovider -q --tb=short -rs --junitxml=results.xml > suite.log 2>&1
```

**Checkout verification.** All 11 files matched the tested copy before this note. From the temporary directory, the following local rerun passed six checks and skipped the sentinel test because the disposable cluster had stopped. That test passed in the full suite above. The staged diff and whitespace check were clean.

```sh
D=$PWD
cd ~/NUS/quantstudy/quantmind
env -i HOME=$D/home PATH=$D/v/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 PYTHON_DOTENV_DISABLED=1 python -m pytest -p no:cacheprovider -q -rs tests/unit/test_followup.py
git diff --cached --stat
git diff --check
```
