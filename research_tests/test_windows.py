from dataclasses import replace
from decimal import Decimal as D
import json

import pytest

from quantmind_research.artifacts import calculate, run, verify
from quantmind_research.data import validate
from quantmind_research.ledger import Account
from quantmind_research.simulation import simulate
from test_accounting import BARS, ROOT
from test_strategies import rule


def load(name):
    return json.loads((ROOT / (name + ".json")).read_bytes())


def test_holiday_and_early_close():
    bars = validate(load("etf"))
    assert bars[2].session == "2025-11-26" and bars[3].closing == "2025-11-28T18:00:00Z"
    log = simulate(bars[:4], rule("hold"), Account(D(1000)))
    assert log["fills"][0]["eligible"] == log["fills"][0]["time"] == bars[3].opening


def test_spot_schedule_and_ties():
    data = load("spot")
    bars = validate(data)
    log = simulate(bars[:5], rule("hold", "0.02", lot=D("0.001")), Account(D(1000)), lot=D("0.001"))
    assert bars[2].available == bars[3].opening
    assert log["fills"][0]["time"] == bars[4].opening
    for key in ("bars", "sessions"):
        del data[key][3]
    with pytest.raises(ValueError, match="contiguous"):
        validate(data)


def test_split_on_pending_and_held():
    data = load("etf")
    data["actions"] = [dict(type="split", effective=data["sessions"][1]["open"], ratio="2")]
    assert validate(data)[1].split == 2
    bars = [BARS[0], replace(BARS[1], first=D(50), last=D(50), split=D(2)),
            replace(BARS[2], first=D(25), last=D(25), split=D(2))]
    def targets(history, factor):
        assert len(set(history)) == 1
        return D(len(history)+1)*factor
    log = simulate(bars, targets, Account(D(1000)), fee=D(0))
    assert [f["quantity"] for f in log["fills"]] == [4, 4]
    assert [f["target"] for f in log["fills"]] == [4, 12]
    assert all(r["equity"] == 1000 for r in log["ledger"])
    assert [r["target"] for r in log["orders"] if r["status"] == "adjusted"] == [4, 12]
    assert log["ledger"][-1]["units"] == 12


def test_reverse_split_rejects_residual():
    bars = [BARS[0], replace(BARS[1], split=D("0.5"))]
    with pytest.raises(ValueError, match="fractional residual"):
        simulate(bars, lambda h, f: 1, Account(D(1000)))


def test_delayed_publication_and_window_end():
    bars = [replace(BARS[0], available=3), BARS[1], replace(BARS[2], available=7)]
    log = simulate(bars, lambda h, f: 2 if len(h)==1 else None, Account(D(1000)))
    assert [d["time"] for d in log["decisions"]] == [3]
    assert log["fills"][0]["time"] == 5


@pytest.mark.parametrize("market", ["etf", "spot"])
@pytest.mark.parametrize("window", ["roll1", "roll2", "holdout"])
def test_independent_windows(market, window, tmp_path):
    for name in ("cash", "hold", "sma3"):
        path = ROOT / f"{market}-{window}-{name}.json"
        raw = path.read_bytes()
        config = json.loads(raw)
        log, stats = calculate(raw, (ROOT/config["dataset"]).read_bytes())
        first = log["ledger"][0]
        assert first["cash"] == 1000 and first["fees"] == first["units"] == 0
        assert stats["closes"] == 4
        assert first["time"][:10] >= config["window"]["first"]
        if name != "cash":
            assert log["decisions"][0]["session"] == config["window"]["first"]
        if log["orders"]:
            assert log["orders"][-1]["status"] != "pending"
        ids = [row["event_id"] for table in log.values() for row in table]
        assert sorted(ids) == list(range(1, len(ids)+1))
        assert run(path, tmp_path/name) == verify(tmp_path/name) == stats


def test_split_at_boundary_rebases_only_visible_history():
    bars = [BARS[0], replace(BARS[1], last=D(104)),
            replace(BARS[2], split=D(2), first=D(52), last=D(53))]
    observations = []

    def capture(history, factor):
        observations.append((history, factor))
        return 2

    log = simulate(bars, capture, Account(D(1000)), warmup=2)
    assert observations == [((50, 52, 53), 1)]
    assert log["orders"][-1]["status"] == "expired"
    assert log["ledger"][0]["cash"] == 1000


def test_delayed_pre_split_price_rebased_once():
    bars = [replace(BARS[0], available=3),
            replace(BARS[1], first=D(50), last=D(50), split=D(2)), BARS[2]]
    observations = []

    def capture(history, factor):
        observations.append((history, factor))

    simulate(bars, capture, Account(D(1000)))
    assert observations[:2] == [((50,), 2), ((50, 50), 2)]


def test_actions_require_unique_effective_opens():
    data = load("etf")
    action = dict(type="split", effective=data["sessions"][0]["close"], ratio="2")
    data["actions"] = [action]
    with pytest.raises(ValueError, match="scheduled open"):
        validate(data)
    action["effective"] = data["sessions"][1]["open"]
    data["actions"].append(action.copy())
    with pytest.raises(ValueError, match="Unsupported action"):
        validate(data)
