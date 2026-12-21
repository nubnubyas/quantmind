"""Common comparison eligibility is independent of the eventual trading signal."""
import json
from unittest.mock import patch

import pytest

from quantmind_research.artifacts import calculate
from test_accounting import ROOT


def comparison(market, rule, *, warmup=2, sessions=4, roll="roll1", units=None):
    config = json.loads((ROOT / f"{market}-{roll}-{rule}.json").read_bytes())
    raw = (ROOT / config["dataset"]).read_bytes()
    schedule = json.loads(raw)["sessions"]
    window = config["window"]
    start = next(i for i, row in enumerate(schedule) if row["id"] == window["first"])
    window.update(warmup=warmup, last=schedule[start + sessions - 1]["id"])
    if units is not None:
        config["parameters"]["units"] = units
    return calculate(json.dumps(config).encode(), raw)


@pytest.mark.parametrize("rule", ["cash", "hold", "sma3"])
@pytest.mark.parametrize("warmup", [0, 1])
def test_comparisons_require_two_prior_closes(rule, warmup):
    with pytest.raises(ValueError, match="two warm-up"):
        comparison("etf", rule, warmup=warmup)


@pytest.mark.parametrize("rule", ["cash", "hold", "sma3"])
@pytest.mark.parametrize("market,sessions", [("etf", 1), ("spot", 2)])
def test_no_strictly_later_open(rule, market, sessions):
    with pytest.raises(ValueError, match="eligible open"):
        comparison(market, rule, sessions=sessions)


@pytest.mark.parametrize("market,sessions", [("etf", 2), ("spot", 3)])
def test_minimum_window_has_common_entry_timing(market, sessions):
    hold, sma = [comparison(market, name, sessions=sessions)[0] for name in ("hold", "sma3")]
    for log in (hold, sma):
        first = log["decisions"][0]
        assert first["time"] == log["ledger"][0]["time"]
        assert first["time"] < first["eligible"] == log["fills"][0]["time"]
    assert hold["fills"][0]["time"] == sma["fills"][0]["time"]


def test_flat_sma_cannot_hide_invalid_etf_quantity():
    log, _ = comparison("etf", "sma3", sessions=2, roll="roll2")
    assert [d["target"] for d in log["decisions"]] == [0, 0]
    assert not log["fills"]
    with patch("quantmind_research.artifacts.simulate") as simulate:
        with pytest.raises(ValueError, match="lot increment"):
            comparison("etf", "sma3", sessions=2, roll="roll2", units="0.5")
        simulate.assert_not_called()


@pytest.mark.parametrize("rule", ["hold", "sma3", "cash"])
def test_off_grid_spot_reference_rejected(rule):
    with pytest.raises(ValueError, match="lot increment"):
        comparison("spot", rule, units="0.0015")
