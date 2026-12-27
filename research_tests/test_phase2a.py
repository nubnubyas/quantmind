"""Synthetic causality and hand-derived peak-to-trough checks."""
from decimal import Decimal as D
from hashlib import sha256
import json

import pytest

from quantmind_research.artifacts import calculate
from quantmind_research.ledger import metrics
from test_accounting import ROOT


def replay(case, index=None, field=None, price=None):
    config = json.loads((ROOT / (case + ".json")).read_bytes())
    data = json.loads((ROOT / config["dataset"]).read_bytes())
    if index is not None:
        bar = data["bars"][index]
        bar[field] = price
        bar["high"] = str(max(D(bar["high"]), D(price)))
        bar["low"] = str(min(D(bar["low"]), D(price)))
    snapshot = json.dumps(data).encode()
    config["dataset_sha256"] = sha256(snapshot).hexdigest()
    log, _ = calculate(json.dumps(config).encode(), snapshot)
    return sorted((row for table in log.values() for row in table), key=lambda row: row["event_id"])


@pytest.mark.parametrize("case,index,field,price,first_change", [
    ("etf-roll1-sma3", 1, "close", "110", 2),  # warm-up changes first target only after mark
    ("etf-roll1-sma3", 2, "close", "90", 1),
    ("etf-roll1-sma3", 3, "open", "107", 5),  # earlier decision and status unchanged
    ("etf-roll1-sma3", 3, "close", "90", 7),  # opening fill already complete
    ("etf-roll1-sma3", 4, "close", "110", 10),
    ("etf-roll1-sma3", 5, "open", "108", 14),
    ("etf-roll1-sma3", 5, "close", "115", 16),
    ("etf-roll1-sma3", 6, "open", "120", None),
    ("spot-roll1-hold", 3, "open", "9999", None),  # equal-time opening skipped
    ("spot-roll1-hold", 4, "open", "10800", 6),
    ("spot-roll1-hold", 5, "close", "10100", 9),
    ("spot-roll1-hold", 6, "close", "9500", None),
])
def test_first_affected_event(case, index, field, price, first_change):
    original = replay(case)
    changed = replay(case, index, field, price)
    if first_change is None:
        assert original == changed
    else:
        offset = first_change - 1
        assert original[:offset] == changed[:offset]
        assert original[offset] != changed[offset]


@pytest.mark.parametrize("count,expected", list(enumerate(
    ("0", "0.25", "0.25", "0.25", "0.30", "0.30", "0.36"), start=1)))
def test_drawdown_prefixes(count, expected):
    # Initial 100. Losses from separate peaks are 30/120, 45/150 and 54/150.
    path = [120, 90, 120, 150, 105, 150, 96]
    rows = [dict(event="close", equity=D(x), cash=D(x), units=D(0), mark=D(1), fees=D(0))
            for x in path[:count]]
    assert metrics(dict(ledger=rows, fills=[]), D(100))["max_drawdown"] == D(expected)


def test_delayed_close_cannot_change_intervening_execution():
    from dataclasses import replace
    from quantmind_research.data import validate
    from quantmind_research.ledger import Account
    from quantmind_research.simulation import simulate
    from test_strategies import rule

    bars = validate(json.loads((ROOT / "etf.json").read_bytes()))[:6]
    publication = "2025-12-01T15:00:00Z"
    bars[3] = replace(bars[3], available=publication)

    def run(price):
        sample = bars.copy()
        sample[3] = replace(sample[3], last=D(price))
        return simulate(sample, rule("sma3"), Account(D(1000)), warmup=2)

    base, edited = run(104), run(90)
    # Retrospective marks can differ before publication, trade instructions cannot.
    for table in ("decisions", "orders", "fills"):
        assert [r for r in base[table] if r["time"] < publication] == [
            r for r in edited[table] if r["time"] < publication]
    assert [log["decisions"][1]["time"] for log in (base, edited)] == [publication] * 2
    assert [log["decisions"][1]["target"] for log in (base, edited)] == [2, 0]
    assert edited["decisions"][1]["eligible"] == bars[5].opening
