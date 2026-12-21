# Technology review against architecture v0.1

**Recommendation for 712d9e3** — Keep the assistant in one Python application. Build one independently runnable, deterministic research workflow before adding agents or another execution framework. These are proposals based on the [audit](CODEBASE_AUDIT.md) and upstream documentation. No candidate engine was benchmarked.

## Decisions and alternatives

| Area | Proposed decision | Evidence, trade-off and reconsideration trigger |
|---|---|---|
| Python, FastAPI, Streamlit | Retain existing interfaces and add an offline research command first. | API and UI contracts have tests. A separate frontend increases work before research outputs stabilise. Reassess when visual comparisons require linked charts. |
| LangGraph | Repair existing chat routing, keep the experiment pipeline as ordinary functions. | [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) support pause and resume with persisted state. They require replay-safe effects. Six proposed AI roles can begin as prompts with typed outputs. Split only where independent evaluation shows a gain. |
| Model integration | Keep LLMClient behind a narrow protocol with a fake for tests. | The current DeepSeek configuration depends on ChatOpenAI. Add a provider only after comparing structured-output validity, citation support, latency, privacy and cost on identical inputs. Abstraction cannot guarantee model equivalence. |
| Retrieval | Preserve Qdrant for papers while measuring a lexical baseline. | [Hybrid queries](https://qdrant.tech/documentation/concepts/hybrid-queries/) combine ranked sources. Rank is query-dependent. Compare recall at five, citation precision and abstention on answerable and missing-source cases. A small lesson library may need only text search. Avoid operating two vector indexes. |
| Data | Start with immutable source files, Parquet snapshots, pandas and NumPy. Add DuckDB for repeated multi-file queries. | [DuckDB](https://duckdb.org/docs/data/parquet) can push projections and filters into scans. CSV remains useful for tiny hand-checked cases. Defer Polars until profiling a representative workload shows a memory or latency bottleneck worth another dataframe API. |
| State | Keep SQLite for local graph checkpoints. Use versioned JSON manifests and files for the first experiments. | PostgreSQL already serves unrelated tables. Adding run tables now requires migrations. Adopt PostgreSQL metadata when concurrent writers, permissions or cross-run querying justify it. Keep large artifacts outside rows and verify hashes. |
| Backtesting | Use a small independent accounting fixture and the existing Backtrader example as a comparison. Evaluate VectorBT for sweeps. | [VectorBT Portfolio](https://vectorbt.dev/api/portfolio/base/) supports orders, signals and custom order logic. Fast sweeps increase selection bias and complicate shared cash sequencing. Retain one primary simulator after reconciling orders and balances. |
| Event-driven trading | Defer NautilusTrader until order lifecycle and replay requirements exist. | [NautilusTrader](https://nautilustrader.io/docs/latest/concepts/backtesting/) offers event-driven simulation. More detailed exchange configuration adds complexity and cannot recover unseen intrabar order. Compare against the same fixture before accepting an engine migration. |
| Connectivity | Start with files. Compare one venue-native public data interface with [CCXT](https://github.com/ccxt/ccxt/wiki/Manual) only if a second venue is likely. | A common interface reduces repeated work but venue-specific timestamps, precision, gaps and fees remain. Select US data independently of brokerage based on adjustment history, point-in-time coverage, licensing, corrections and cost. No execution credentials needed. |
| Operations | Retain pytest and Docker packaging. Keep LangSmith optional. | Add structured local logs with run ID, tool outcome, timing and data version. Redaction reduces debugging detail. Require explicit consent before exporting traces. Docker packaging alone cannot certify generated-code isolation. |

## Proposed experiment contract

Use a versioned, allowlisted strategy ID plus validated parameters. A strategy consumes only observations available at decision time and returns target weights. An independent layer checks data freshness, limits and cash before simulation. Separate decisions, orders, fills and valuation. This deliberately excludes unrestricted Python and high-frequency logic.

Retain instrument, venue, quote currency, event and availability timestamps, timezone, session, adjustment policy, source revision and checksum. Preserve raw and adjusted series separately. Check [NYSE sessions](https://www.nyse.com/markets/hours-calendars) and [spot candle gaps](https://docs.cdp.coinbase.com/exchange/reference/exchangerestapi_getproductcandles) before aligning assets. Never equate the absence of a bar with a tradable unchanged price.

Record code revision and dirty state, environment lock hash, dataset hash, seed, split boundaries, parameter trials, benchmark, fill convention, fee schedule, annualisation basis and artifact checksums. [Backtest overfitting research](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf) motivates retaining rejected trials too. Avoid annualising a mixed calendar with an unexplained constant.

## Selection experiment before adoption

1. Freeze a tiny exact ledger and a larger representative panel. Specify rounding, fill priority, execution lag, dividend treatment and cost rules before comparing engines.
2. Include no trade, gap open, simultaneous buys with scarce cash, fractional rounding, a split and a rejected order. Compare each fill, position, fee and cash balance against an independent calculation. Reject unexplained differences even when final returns match.
3. On identical hardware, measure cold start separately from repeated runs, peak memory and median elapsed time over five warm runs. Record maintenance effort and any unsupported semantics. Prefer the simplest passing option that meets the agreed workload.
4. If paper trading later requires partial fills, cancellations or reconnect replay, run a separate event-driven trial. [LEAN’s reality-model categories](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/key-concepts) offer an independent checklist. No engine choice grants permission to trade.
