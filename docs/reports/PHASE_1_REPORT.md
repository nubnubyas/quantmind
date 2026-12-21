# Phase 1 · Offline synthetic research

**Status — complete.** [PR #1](https://github.com/nubnubyas/quantmind/pull/1) merged reviewed commit `4585fca` into `main` as `b55390a` on 2026-12-21 UTC. The original examples were generated at 244d18a. See the [corrective pass](#comparison-contract-corrective-pass) for updated eligibility, validation and replay evidence. This is a small reference simulator, not a trading system. All dates, prices, instruments, actions and schedules are synthetic. Neither performance inference nor production readiness follows from these tests.

## Reproduce the accounting case

Use CPython 3.12 from the repository root. Runtime requires only PyArrow 26.0.1. With pinned wheels available locally, install from that directory. If already installed, skip the install. No assistant configuration or service is needed.

```sh
python3.12 -m venv .venv-research
source .venv-research/bin/activate
python -m pip install --no-index --find-links /path/to/wheels -r requirements-research-dev.txt
python -m pytest -q -p no:cacheprovider research_tests
python -m quantmind_research run --config fixtures/research/accounting.json --out runs/accounting
python -m quantmind_research verify runs/accounting
python -m quantmind_research verify examples/research/accounting
python -m quantmind_research verify examples/research/etf-roll1-sma3
python -m quantmind_research verify examples/research/spot-roll1-hold
```

Use a fresh destination for every run. Verify recomputes from the embedded snapshots without writing outputs. A successful command prints the numerical summary. Bad data, an existing output directory, mismatched files or changed research source cause a nonzero exit. An interrupted write can leave a partial directory. A directory without a complete, verified manifest is unusable.

### Independent expected values

The hand-authored [fixture](../../fixtures/research/expected.json) predates the calculation code. Its columns are event, cash, position, mark, equity and accumulated fees. Tests compare both the in-memory ledger and the shipped Parquet rows to this fixture. The separate fixture rule requests two units at the first close, zero at the second and no further action.

| Event | Cash | Units | Mark | Equity | Fees |
|---|---:|---:|---:|---:|---:|
| First close | 1000 | 0 | 100 | 1000 | 0 |
| Next open buy | 793 | 2 | 103 | 999 | 1 |
| Second close | 793 | 2 | 105 | 1003 | 1 |
| Next open sell | 994 | 0 | 101 | 994 | 2 |
| Terminal close | 994 | 0 | 101 | 994 | 2 |

Gross change is 2 × (101 − 103) = −4 USD. Two $1 charges give net P&L −6 USD and total return −0.006. Notional is 206 + 202 = 408 USD. Turnover is 0.408. Mean exposure is (0 + 210/1003 + 0)/3 = 0.069790628116. Max drawdown is 9/1003 = 0.008973080758. The $999 opening equity is outside the close-only drawdown samples.

## Contracts and timing

- [data.py](../../quantmind_research/data.py) validates one synthetic USD instrument per snapshot. Bars-v1 JSON has raw OHLCV, lot and tick, market, timezone, explicit calendar and actions. Canonical UTC timestamps use whole seconds. Numeric input strings accept up to 12 integer and 8 fractional digits. Reject inconsistent OHLC, off-tick prices, zero or negative volume, missing expected rows, duplicated keys, unsorted dates, unknown adjustments and unsupported actions. Spot days must be contiguous midnight-to-midnight UTC. The explicit ETF calendar is authoritative. It is not checked against an exchange. Removing a session from both schedule and rows would require a trusted external calendar to detect an unscheduled gap.
- Research-v1 config identifies a sibling dataset file and its byte hash, rule and version, parameters, cash, per-fill fee, slippage in bps, strict timing and inclusive window. Only fixture, cash, hold and sma3 are selectable. No arbitrary imports, code strings, model calls or randomness. The Python functions themselves are for trusted local callers.
- [simulation.py](../../quantmind_research/simulation.py) marks at close, processes the opening event, then publishes the observation when timestamps coincide. The close mark is a retrospective valuation only. A rule receives only available price history. Availability cannot precede the close or reach the following close. A publication beyond the terminal close creates no decision. An opening is eligible only if its timestamp is **strictly greater** than decision availability. The eligible field is the next scheduled open in the window or null, never a price. For continuous spot bars, a close at day two's opening cannot trade until day three's opening. An older eligible order may fill at day two's opening.
- At most one target is pending. No instruction leaves it intact. A new instruction supersedes it, even if the replacement fails validation. A request matching current holdings cancels any pending instruction and records a no-trade cancellation. Invalid lots, short targets and insufficient cash are rejected. Unfilled terminal instructions expire. Orders record transitions by order ID. Only actual fills incur charges. A fill trades target minus actual units, in full, without resizing, borrowing or forced liquidation.
- Raw ETF splits at an opening support ratios 2 or 0.5, up to eight actions. Existing holdings and a pending target are multiplied once before the fill. The pending order retains its original ID and records the adjustment. Quantity is recomputed from those adjusted levels, never separately multiplied. Rebase historical indicator prices and the prior valuation reference by division. For delayed publication across the split, rebase the incoming old price once. Fractional residuals outside the lot grid abort the run. First-window quantities use first-window opening units. Pre-window history is rebased without inheriting holdings. Dividends, cash-in-lieu and other actions are unsupported.

## Financial conventions

[ledger.py](../../quantmind_research/ledger.py) uses Decimal with 60-digit calculation precision. Let C₀ be positive starting cash, q signed fill units, p the opening price, b adverse basis points, F fee, U held units, M close mark and E equity. USD cash does not earn interest. No spread, taxes, volume matching, partial fills or market impact. Slippage is a configurable cost proxy.

| Measure | Definition |
|---|---|
| Fill price | P = p × (1 + sign(q) × b/10000). No extra tick rounding of simulated cost. |
| Cash and holdings | Cash changes by −qP − F. Holdings change by q. F is the configured nonnegative fee rounded to cents half-even per fill. |
| Equity | Cash + U × M. Use observed opening mark for fill ledger entries. |
| Fees and notional | Sum of F and sum of absolute qP over fills respectively. Neither includes expired or rejected orders. |
| Net P&L and return | Terminal marked equity less C₀, then divide by C₀ for return. Fees and slippage are already reflected. |
| Turnover | Total traded notional divided by C₀. Both buy and sell legs count. |
| Average exposure | Arithmetic mean of U × M / E at all scored closes, including the last. Zero equity contributes zero. No time weighting. |
| Maximum drawdown | Largest (peak − E)/peak, with running peak seeded by C₀ and updated at every scored close including terminal marked equity. No intrabar samples. |

Ratios are fractions rounded to 12 decimal places half-even. Cash and notionals retain decimal precision. No annualisation or risk-adjusted estimates.

## Fixed rules and chronological evaluation

[strategies.py](../../quantmind_research/strategies.py) uses a fixed three-close window. Cash never trades. Hold requests the reference quantity at the first eligible decision. SMA requests that quantity when three times the latest close exceeds the trailing three-close sum, otherwise zero. Equality is flat. Post-entry splits scale the reference quantity. There is no fitting, parameter search, holdout feedback or model selection.

Each 12-session synthetic series has two overlapping rolling windows (one-based sessions 3–6 and 5–8) and a separate holdout (9–12). Each starts at $1,000, flat, no outstanding requests or fees, with two earlier closes for indicators only. No warm-up decisions, fills or performance samples. The first scored close becomes the common decision point at its availability timestamp. Four scored closes per window. Each end expires pending instructions and marks remaining positions, with no cash carry to the next run. The rolling results overlap and must not be compounded. The holdout is a mechanical illustration, not statistical evidence.

[All 18 summaries](../../examples/research/windows.json) record three fixed rules × three windows × two instruments. Use the corresponding filename under fixtures/research as the config. Common settings are $1 per fill and zero slippage. ETF uses two whole units. Spot uses 0.02 units at 0.001 increments. Prices are deliberately related across instruments. The 18 replays demonstrate reproducibility. Only the separate accounting fixture has been independently hand-reconciled.

| Shipped replay | Observation |
|---|---|
| [ETF roll 1 SMA](../../examples/research/etf-roll1-sma3/) | Two fills, terminal units 0, equity $994. The calendar skips a synthetic holiday and includes an early close. |
| [Spot roll 1 hold](../../examples/research/spot-roll1-hold/) | One fill, terminal units 0.02, cash $791 and marked equity $989. Equal-time opening is skipped. |

## Reproduction and integrity

[artifacts.py](../../quantmind_research/artifacts.py) copies config and input bytes and emits decisions, orders, fills and ledger Parquet tables, summary JSON and a run-v1 manifest. Integer event IDs are sequential across tables. Row order follows simulation order. Decimal fields are exact base-ten strings without redundant trailing fractional zeros. Canonical SHA-256 covers sorted-key compact JSON of all logical rows and metrics, including ordered arrays. Separate file digests cover stored bytes. Verification checks all seven data files, recomputes results, reads the actual Parquet rows and compares both canonical content and digest. Output paths, Git revision, dirty flag, Python and PyArrow versions are outside numerical comparison.

Source fingerprinting hashes a sorted mapping of package Python filenames to their actual byte hashes, including uncommitted or untracked edits. Git metadata is optional and limited to the package for the dirty flag. Without local Git metadata or executable the revision and flag are null. This is not a full environment or repository fingerprint. Verification requires identical research source bytes. Each manifest records the exact package fingerprint separately from the checkout revision and dirty flag. The manifest is unsigned. Hashes detect inconsistent content, not authenticity, trusted provenance or deliberate replacement of an entire consistent bundle. Use trusted local inputs and artifacts.

## Verification record

Executed sequentially with CPython 3.12.12, PyArrow 26.0.1 and pytest 9.2.0. A temporary virtual environment was populated offline from already installed package files, including pytest dependencies. A separate wheel-install rehearsal was not performed. Research tests used an empty environment with a private HOME, no service credentials, no automatic pytest plugins and no assistant packages. A subprocess test also clears PATH, rejects Python socket operations and checks loaded modules for prohibited imports during run and verify. No external services or Docker were needed.

| Checkpoint | Evidence |
|---|---|
| 1A | 7 passed. Exact ledger, strict tie, replacement, cancellation, expiry, negative and off-lot targets, gap rejection, fees and slippage. |
| 1B | 18 passed after fixing inconsistent decimal serialization. Initial run had 17 passes and one mismatch between 994.00 and 994. Verified independent repeat runs, malformed inputs, tampering and unknown strategies. |
| 1C | 24 passed after fixing a missing summary assignment exposed by two CLI tests. Added fixed rules, fractional holdings, terminal drawdown, zero trading and future-price perturbation. |
| 1D | 35 passed initially, 42 after additional timing, split, invalid revision, integrity and isolation checks. All 18 configurations ran and verified. |
| Shipped evidence | 44 research tests passed including verification of the three example bundles, independent hand ledger and all 18 saved summaries. |
| Existing assistant suite | 126 passed, 11 skipped, six embedding tests excluded. Three live provider cases lacked credentials, eight database cases lacked a disposable cluster or sentinel setup. No model weights were requested. The first attempt disabled plugin loading and six async tests could not run. Explicitly enabling AnyIO resolved all six. |

The commands below use D for the private temporary workspace. The first four checkpoints ran in the temporary source copy with HOME=$PWD/home and PATH beginning at $PWD/v/bin. The same suite ran in the repository with these paths. The existing assistant tests used the earlier isolated audit environment.

```sh
env -i HOME=$D/home PATH=$D/v/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider research_tests --tb=short
env -i HOME=$D/home PATH=/private/tmp/quant-audit-712d9e3/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 PYTHON_DOTENV_DISABLED=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p anyio.pytest_plugin -p no:cacheprovider -q tests --ignore=tests/unit/test_embedding.py -rs --tb=short
git diff --cached --check
```

[Phase 0 limitations](PHASE_0_REPORT.md) remain in force. This work introduces no real data, broker adapters, optimisation, paper trading, live trading or model execution. No QuantLearning files were changed. Stop for independent review.

## Comparison contract corrective pass

**Both findings confirmed on a04144d and corrected.** The new tests in research_tests/test_comparison_contract.py gave 16 failures and two passes before the corrections. The valid minimum windows already shared timing. The other cases exposed missing admission checks.

### Common eligibility

In a two-session ETF window, zero historical closes gave hold no decision, and one historical close gave it only a terminal request. Two prior closes allow a first scored decision but still cannot guarantee a later opening. For instance, the second opening of a two-session spot window coincides with first-close availability.

[data.inputs](../../quantmind_research/data.py) now requires exactly two historical observations for cash, hold and SMA3. The final scheduled opening must be strictly later than the availability of the first scored close. Since openings increase, this is equivalent to requiring at least one eligible opening. The supplied schedules need at least two scored ETF sessions or three scored spot sessions. Delayed publication can require more. A valid opportunity does not guarantee a signal or an affordable fill. Both rules still require three visible closes. The accounting fixture alone keeps zero warm-up.

### Reference units

With the first two scored sessions of ETF roll 2, the SMA emitted two zero targets. The old runtime check therefore saw no off-grid target even with 0.5 reference shares. [artifacts.calculate](../../quantmind_research/artifacts.py) now passes the same instrument lot to [strategy construction](../../quantmind_research/strategies.py) and simulation. All comparison rules, including the cash control, require positive reference units divisible by the lot. The flat-path regression checks that simulation is never called. Invalid spot units are also covered. Runtime order checks and split residual handling remain in effect.

### Verification

CPython 3.12.12, PyArrow 26.0.1 and pytest 9.2.0. The initial corrected suite passed 61 cases and rejected the old example source fingerprint as intended. Regeneration in fresh directories preserved every stored data-file hash and canonical numerical hash. Only manifests changed. The complete suite then passed 62 tests with no skips. All 18 published summaries matched. These are repeatability checks, not 18 independent validations of the financial calculations.

```sh
python -m pytest -p no:cacheprovider -q research_tests/test_comparison_contract.py --tb=short
python -m pytest -p no:cacheprovider -q research_tests --tb=short
for bundle in examples/research/*/; do
    python -m quantmind_research verify "$bundle"
done
```

### Deferred before expanding the research scope

- Hand-reconcile one complete SMA experiment and one fractional spot experiment before real-data research.
- Perturb future prices across additional decision, execution and window boundaries.
- Add an independent drawdown path with multiple peaks and recoveries.
- Extend source fingerprint coverage if nested modules or external strategies are introduced.
- Validate sessions against a trusted exchange calendar when real-data support is considered.

Final checkout verification used the working tree at a04144d with the research changes present (dirty=true). The preceding full-suite command passed all 62 tests with zero failures and zero skips. Each bundle was regenerated with the CLI using a fresh directory, then verified against its stored source fingerprint and replayed with the commands above. Accounting finished at $994, ETF roll 1 SMA at $994 and spot roll 1 hold at $989 in marked equity. For each bundle the seven data-file hashes and canonical numerical hash matched a04144d. Only the three manifests required replacement. The expected ledger was checked byte-for-byte with `git show a04144d:fixtures/research/expected.json | cmp - fixtures/research/expected.json` and was unchanged.
