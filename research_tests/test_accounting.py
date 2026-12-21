import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from quantmind_research.ledger import Account
from quantmind_research.simulation import Bar, simulate

ROOT = Path(__file__).resolve().parents[1] / "fixtures/research"
BARS = [Bar("a", 1, 2, 2, D(99), D(100)), Bar("b", 3, 4, 4, D(103), D(105)),
        Bar("c", 5, 6, 6, D(101), D(101))]


def run(bars=BARS, targets=(2, 0, None), **kw):
    def rule(history, factor):
        return targets[len(history)-1]
    return simulate(bars, rule, Account(D(1000)), **kw)


def test_independent_ledger():
    expected = json.loads((ROOT / "expected.json").read_text())
    log = run()
    assert len(log["ledger"]) == len(expected)
    for row, (event, *values) in zip(log["ledger"], expected):
        assert row["event"] == event
        assert [row[k] for k in ("cash", "units", "mark", "equity", "fees")] == list(map(D, values))
    assert [(r["time"], r["quantity"], r["price"]) for r in log["fills"]] == [(3, 2, 103), (5, -2, 101)]
    assert all(r["time"] > r["decision"] for r in log["fills"])


def test_equal_spot_open_deferred():
    bars = [Bar("a", 0, 1, 1, D(90), D(100)), Bar("b", 1, 2, 2, D(110), D(120)),
            Bar("c", 2, 3, 3, D(130), D(140))]
    log = run(bars, (1, 2, None))
    assert [(f["time"], f["quantity"], f["price"]) for f in log["fills"]] == [(2, 1, 130)]
    assert log["orders"][-1]["status"] == "expired"


@pytest.mark.parametrize("target,reason", [(-1, "short"), (D("0.1"), "invalid_lot"), (10, "insufficient_cash")])
def test_reject(target, reason):
    log = run(targets=(target, None, None))
    assert not log["fills"] and log["orders"][-1]["reason"] == reason
    assert log["ledger"][-1]["cash"] == 1000


def test_replacement_cancellation_expiry():
    bars = [Bar("a", 0, 1, 2, D(90), D(100)), Bar("b", 2, 3, 3, D(110), D(120)),
            Bar("c", 4, 5, 5, D(130), D(140))]
    log = run(bars, (1, 2, 3))
    assert [o["status"] for o in log["orders"]] == ["pending", "replaced", "pending", "filled", "pending", "expired"]
    assert log["fills"][0]["quantity"] == 2 and log["ledger"][-1]["fees"] == 1
    cancelled = run(bars, (1, 0, None))
    assert "cancelled" in [o["status"] for o in cancelled["orders"]]
    assert not cancelled["fills"]


def test_costs_and_target_delta():
    log = run(targets=(2, 3, None), fee=D(0))
    assert [r["quantity"] for r in log["fills"]] == [2, 1]
    assert log["ledger"][-1]["cash"] == 693
    assert run(fee=D("2.005"))["ledger"][-1]["cash"] == 992
    assert run(slippage_bps=D(100))["ledger"][-1]["cash"] == D("989.92")


def test_invalid_revision_does_not_leave_a_stale_order():
    bars = list(BARS)
    bars[0] = Bar("a", 1, 2, 3, D(99), D(100))
    log = run(bars, (2, -1, None))
    assert [o["status"] for o in log["orders"]] == ["pending", "replaced", "rejected"]
    assert not log["fills"]
