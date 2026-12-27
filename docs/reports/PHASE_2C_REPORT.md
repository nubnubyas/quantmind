# Phase 2C · Synthetic cash distributions

**Submitted for independent review.** Baseline 28bfdd0. [Contract](../../research_tests/evidence/phase2c/CONTRACT.md), [financial worksheets](../../research_tests/evidence/phase2c/WORKSHEETS.md) and [SHA-256 list](../../research_tests/evidence/phase2c/freeze.sha256) committed at 3306cba before source edits. Implementation 408bd49. No historical execution. See [daily pilot and open questions](../QM_DAILY_001.md).

## Contract and scope

- [Input validation](../../quantmind_research/data.py) keeps research-v1 configuration. Opt-in synthetic USD ETF bars-v2 supports uniquely identified ordinary dividends and existing splits within eight total actions. Ex-date must be scheduled. Payable may fall outside the window. Reject duplicate IDs, ambiguous same-day entitlements or simultaneous ex-date and split. The supplied calendar is authoritative.
- [Event loop](../../quantmind_research/simulation.py) and [ledger](../../quantmind_research/ledger.py) settle first at a scheduled open strictly after payable, then accrue from prior holdings before trading. Every transition records ID, gross rate, quantity, amount, ex-date, payable date, cash, outstanding and time. Only paid transitions move spendable cash. A claim absent a later paid event remains open at cutoff. Existing dollar claims survive splits. No new valuation accompanies a cash event. Dividend runs use fresh opening prices for split and fill marks. Close equity includes unpaid claims exactly once. Warm-up creates no positions or income.
- Precision 60, input rates up to eight decimal places, gross products unrounded including sub-cent values. Existing fees and ratio rounding preserved. No tax, broker rounding, reinvestment or settlement risk model. The fixed raw-price SMA can react to the ex-date drop. End-of-window valuation is retrospective, with no decision from later publications. Pending requests expire without fees.
- [Artifacts](../../quantmind_research/artifacts.py) select run-v2 for bars-v2 even when no action occurs. This keeps earlier output independent of future actions. distributions.parquet and outstanding ledger balances join the canonical replay. Original v1 outputs retain their schema. Strict source checks remain active. Old archived manifests require their original checkout.

## Reconciliation

[Fixture](../../fixtures/research/dividend-sma3.json) and [tests](../../research_tests/test_dividends.py) reproduce the frozen example. X excludes the entry-day purchase. A earns 0.66666666 and B earns 0.83333334 on two units each, including B before liquidation. A pays after sale. Terminal cash 994.66666666 plus outstanding 0.83333334 equals equity 995.50. Net −4.50, fees 2, turnover 0.408, exposure 0.082453864212, drawdown 0.005494505495. ETF entry and exit perturbations finish at 986 and 1008. Spot entry and mark perturbations finish at 981 and 993. Delayed hold entry finishes at 989 through the public calculation path. No worksheet disagreements.

## Verification from repository root

CPython 3.12.12 with pinned pytest 9.2.0 and PyArrow 26.0.1. Use a clean environment with requirements-research-dev.txt installed.

```sh
set -e
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
for d in phase2a phase2c; do (cd research_tests/evidence/$d && shasum -a 256 -c freeze.sha256); done
python -m pytest -q -p no:cacheprovider research_tests/test_dividends.py -W error --tb=short
python -m pytest -q -p no:cacheprovider research_tests --ignore=research_tests/test_dividends.py -W error
python -m pytest -q -p no:cacheprovider research_tests -W error
python research_tests/evidence/phase2a/compare.py
for b in examples/research/*/; do python -m quantmind_research verify "$b"; done
D=$(mktemp -d)
python -m quantmind_research run --config fixtures/research/dividend-sma3.json --out "$D/a"
python -m quantmind_research verify "$D/a"
python -m quantmind_research run --config fixtures/research/dividend-sma3.json --out "$D/b"
diff -qr "$D/a" "$D/b"
git diff --exit-code 3306cba -- research_tests/evidence/phase2c
git diff --diff-filter=MD --exit-code 28bfdd0 -- fixtures/research research_tests
```

30 new tests passed in 0.47s, 82 original in 2.36s and 112 combined in 2.64s. Zero skipped. The 2A comparator matched 27 events and 26 fields. Both freeze checks passed. All three original bundles verified, 18 published comparisons matched and two fresh dividend runs were byte-identical on this environment.

The first compatibility run reported 81 passes and one expected source mismatch. Rebuilt each original bundle from its fixture configuration in temporary storage after committing the engine. Compared all 21 original data files byte for byte and all three canonical hashes before replacing only source manifests. Original fixture and test contents unchanged. Package fingerprint 0cdc6e24447acdbeb69ebc1b6ce30a0525f2d9aa6dd87695431d6ee0d0c8cfd9. Source hashes do not authenticate the publisher.
