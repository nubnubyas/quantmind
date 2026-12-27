# Phase 2A · Synthetic verification closed

Independent acceptance against [02eb048](https://github.com/nubnubyas/quantmind/commit/02eb048b449b77156b517615cf2b965df0243e0f) with zero outstanding 2A blockers. Repository integration awaits PR review. No simulator changes. [Qualification](../PHASE_2B_1_QUALIFICATION.md) is documentation only.

## Evidence and independence

The [frozen worksheets](../../research_tests/evidence/phase2a/worksheets.txt) were hand-derived before inspecting event tables in the original pass. Published summary totals and source field definitions were already known. The [checksum](../../research_tests/evidence/phase2a/freeze.sha256) detects changes against the recorded digest. The [comparator](../../research_tests/evidence/phase2a/compare.py) expands worksheet shorthand and checks all ordered logical records and all summary fields without simulator imports. Run with assertions enabled.

| Case | Ledger / decisions / order transitions / fills | Cash + terminal position value | Fees | Net | Exposure | Max drawdown |
|---|---|---|---|---|---|---|
| ETF SMA3 | 6 / 4 / 6 / 2 | 994 + 0 | 2 | −6 | 0.103101512329 | 0.006993006993 |
| Spot hold | 5 / 1 / 2 / 1 | 791 + 198 | 1 | −11 | 0.101306837524 | 0.011 |

The independent reviewer confirmed 62 original and 82 combined passes, 27 events, 26 summary fields, three bundle replays and 64 unchanged baseline archive files. The reviewer additionally reconciled four changed financial cases and exercised delayed publication through the public calculation interface. Those last checks are reviewer-reported evidence outside the committed suite. Of 18 comparison replays, two full cases have independent worksheets. The original standalone accounting fixture remains separate.

## Integration rerun · 27 December 2026 UTC

All 64 baseline archive files matched the checkout byte for byte. The four evidence files and [20 regression cases](../../research_tests/test_phase2a.py) matched the accepted ZIP. Frozen SHA-256 27338b7dcebe65923e50498280fd87455ed6e6f9405bfacb26d7cd19386e2787 unchanged. CPython 3.12.12, PyArrow 26.0.1, pytest 9.2.0. The prior temporary environment lacked pytest. Recreated a disposable environment using the pinned requirements. Reproduce from repository root with Python 3.12.

```sh
set -e
V=$(mktemp -d)
python3.12 -m venv "$V"
"$V/bin/python" -m pip install --only-binary=:all: -r requirements-research-dev.txt
export PATH="$V/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
unset PYTHONOPTIMIZE
E=research_tests/evidence/phase2a
(cd "$E" && shasum -a 256 -c freeze.sha256)
python -m pytest -q -p no:cacheprovider research_tests --ignore=research_tests/test_phase2a.py -W error
python -m pytest -q -p no:cacheprovider research_tests -W error
python "$E/compare.py"
python "$E/purge_rehearsal.py"
for b in examples/research/*/; do python -m quantmind_research verify "$b"; done
```

62 passed in 6.49s and 82 in 2.36s. No skips. All 27 events and 26 summary values matched. Verified terminal equities 994 accounting, 994 ETF and 989 spot. Six synthetic copies removed with one control preserved. The rehearsal establishes no operational isolation or backup deletion guarantee.

## Deferred

Harden comparator checks against optimized execution. Turn reviewer-only perturbation reconciliations and delayed-publication interface checks into permanent regression fixtures. Before dividend work, specify entitlement valuation with a stale previous mark and rounding boundaries for rates, accruals, settlements and reporting. Revisit fingerprint coverage if package structure expands. No historical access is authorized.
