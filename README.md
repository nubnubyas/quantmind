# QuantMind

QuantMind currently provides local research chat, hybrid paper retrieval, research planning and display-only Python examples. Legacy interview and application tools remain pending a separate retirement review. The future trading platform is described in [Architecture](docs/ARCHITECTURE.md) and the [roadmap](docs/ROADMAP.md).

**No generated code runs.** Confirming a strategy description requests a text example. The answer has no verified performance, execution result or financial validation. Do not run arbitrary output. The legacy subprocess helper is only for trusted fixed test fixtures and provides no security boundary. There is no broker or trading service.

## Phase 1 · Offline synthetic research

The standalone reference simulator runs only trusted rules on local synthetic data. It needs CPython 3.12 and PyArrow. It has no assistant or service dependencies. In a separate environment with the pinned dependencies already installed, run from the repository root. For offline installation use a populated wheel directory with `python -m pip install --no-index --find-links /path/to/wheels -r requirements-research-dev.txt`. Runtime alone uses requirements-research.txt.

```sh
python -m pytest -q research_tests
python -m quantmind_research run --config fixtures/research/accounting.json --out runs/accounting
python -m quantmind_research verify runs/accounting
python -m quantmind_research verify examples/research/accounting
```

Choose a fresh output directory each time. The accounting case finishes with $994, including $2 in fees. The CLI also accepts the ETF and spot configurations in [fixtures](fixtures/research/). See the [Phase 1 report](docs/reports/PHASE_1_REPORT.md) for conventions, test evidence and limits. These synthetic results establish no trading advantage.

## Assistant setup

Use CPython 3.12 from the repository root. The lock contains exact constraints for the tested macOS environment. Platform-specific dependencies may differ on Linux.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -r requirements-dev.txt
python -m pip check
cp -n .env.example .env
```

For runtime only substitute requirements.txt. Protect .env with owner-only permissions. Set QUANTMIND_LOCAL_TOKEN to a fresh 64-character random hexadecimal value in a password manager. Use the same private value for both local processes. QUANTMIND_LOCAL_USER defaults to default-user. Set DEEPSEEK_API_KEY and check DEEPSEEK_BASE_URL and model names before requesting model responses. Leave provider secrets empty during offline testing.

```sh
python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
# From a second activated shell at the same repository root
python -m streamlit run src/ui/streamlit_app.py --server.address 127.0.0.1
```

Open [the UI](http://127.0.0.1:8501) or check [API metadata](http://127.0.0.1:8000/openapi.json). Startup needs no model weights. Retrieval requires a running Qdrant, a populated papers collection and compatible dense and sparse models. First use may download models. PostgreSQL is for existing SQL features. SQLite handles local checkpoints. Docker Compose can start the supporting services with `docker compose up -d qdrant postgres` after configuration. To run the packaged API instead of the host API use `docker compose up --build api`. Use only a trusted personal machine. Docker startup was not verified in Phase 0.

## Access and storage

- Use one trusted OS account and one API worker. Never publish the UI, databases or API to a LAN, public interface or shared proxy. The UI holds the local credential server-side. Anyone with UI access can act as the owner.
- Both POST routes require an Authorization header containing Bearer and the local token. Use a fresh UUID per thread. /chat takes user_id matching the configured owner, thread_id and message. /resume takes thread_id, the pending interrupt_id and edited_spec. A caller ID alone grants no authority. A stale or mismatched resume returns 409. Resume pending work or start a new conversation.
- SQLite stores unencrypted messages and checkpoints at QUANTMIND_CHECKPOINTS or quantmind_dev.sqlite. Protect files, model caches, database volumes and reports. Rotating the token or changing owners makes old thread namespaces inaccessible. Legacy threads are intentionally separate. Back up the file and original secret securely before rotation. No automatic migration occurs.
- A supplied memory store takes precedence. Without one, profiles, bookmarks and plans use process memory and disappear on restart. Read failures surface as errors. SQL notes and applications remain separate.

## Privacy and evaluation

Model requests send message content and possibly retrieved passages to the configured provider. Use synthetic content unless authorised. External traces and web search default off. QUANTMIND_EXPORT_TRACES=true enables LangSmith after configuration of its key, project and endpoint. Legacy tracing flags alone do not opt the app in. QUANTMIND_WEB_SEARCH=true permits sending search terms to DuckDuckGo during initial retrieval and fallback. Restart after changes.

`python scripts/run_eval.py --limit 1` uses model services and can incur costs. Each run has an in-memory checkpoint database and unique output names by default. Reports may contain responses. The code evaluator checks syntax only. Auto-resume generates text without execution. Legacy benchmark expectations involving sandbox output are historical.

## Verification

```sh
python -m pytest -q --ignore=tests/unit/test_embedding.py -rs
python -m pytest -q tests/unit/test_phase0.py
```

Run without provider keys for offline tests. The full suite also requests FastEmbed weights. Three parser tests require real model credentials. The fixed Backtrader test runs only when that optional library already exists. No backtest framework is required.

Database tests ignore POSTGRES_URL. Only set QUANTMIND_TEST_DATABASE_URL for a dedicated disposable PostgreSQL instance with host 127.0.0.1, database and role both quantmind_test, no query options, and temporary-table rights. Never point tests at application data. The fixture checks actual database and role, uses transaction-local temporary tables, then rolls back. See [Phase 0 results](docs/reports/PHASE_0_REPORT.md) for exact verification and limitations.

## License

MIT

## Phase 0 review notes

**Credential rotation.** The checkpoint namespace is an HMAC over the configured owner and public thread ID, keyed by QUANTMIND_LOCAL_TOKEN. A different token selects a different namespace even with the same owner, thread and SQLite file. Previous conversations remain on disk but are inaccessible under the new credential. An old pending confirmation returns 409. Treat rotation as starting fresh. Keep an appropriately protected backup only if retention is intended. Never re-enable a compromised credential to restore access. This is a local prototype limitation. A future requirement for continuity would justify a separate persistent namespace secret and a reviewed conversion of old keys.

**Benchmark interpretation.** A code score of 0.5 means every extracted Python block is nonempty and parses. A score of 0 means absent, empty or invalid code. Neither score estimates profitability or execution success. Runtime and financial correctness are not evaluated. The aggregate field is now code_syntax_pass_rate across code evaluations, or null when none ran. The old code_exec_rate label was inaccurate. The evaluation CLI uses private volatile memory and checkpoints, reads the configured research index and writes local report files.

**Deployment.** Compose and the API base image now use immutable registry digests. Review image updates explicitly, including compatibility with existing volumes. The container build and runtime still need verification. For the opt-in PostgreSQL sentinel check, see the [corrective test procedure](docs/reports/PHASE_0_REPORT.md#independent-review-follow-up).
