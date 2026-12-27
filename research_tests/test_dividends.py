"""Independent expectations in evidence/phase2c, frozen before engine edits."""
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path

import pytest
import pyarrow.parquet as pq

from quantmind_research.artifacts import calculate, run, verify
from test_accounting import ROOT


def case(name="dividend-sma3"):
    config = json.loads((ROOT / (name + ".json")).read_bytes())
    return config, json.loads((ROOT / config["dataset"]).read_bytes())


def evaluate(config, data):
    raw = json.dumps(data).encode()
    config["dataset_sha256"] = sha256(raw).hexdigest()
    return calculate(json.dumps(config).encode(), raw)


def price(data, i, field, value):
    row = data["bars"][i]
    row[field] = str(value)
    row["high"] = str(max(D(row["high"]), D(value)))
    row["low"] = str(min(D(row["low"]), D(value)))


def test_frozen_contract():
    folder = Path(__file__).parent / "evidence/phase2c"
    for line in (folder / "freeze.sha256").read_text().splitlines():
        digest, file = line.split()
        assert sha256((folder / file).read_bytes()).hexdigest() == digest


def test_hand_ledger_and_claims():
    log, summary = evaluate(*case())
    events = log["distributions"]
    assert [(r["action_id"], r["status"], r["units"], r["amount"], r["cash"], r["outstanding"])
            for r in events] == [
        ("X", "excluded", 0, 0, 1000, 0),
        ("A", "earned", 2, D("0.66666666"), 793, D("0.66666666")),
        ("B", "earned", 2, D("0.83333334"), 793, D("1.5")),
        ("A", "paid", 2, D("0.66666666"), D("994.66666666"), D("0.83333334"))]
    assert events[0]["event_id"] < log["fills"][0]["event_id"]
    assert events[2]["event_id"] < log["fills"][1]["event_id"]
    assert events[-1]["time"] == "2025-12-03T14:30:00Z"
    assert all("equity" not in row and "mark" not in row for row in events)
    assert [(r["event"], r["mark"], r["units"], r["equity"]) for r in log["ledger"]] == [
        ("close", 100, 0, 1000), ("fill", 103, 2, 999), ("close", 104, 2, 1001),
        ("close", 102, 2, D("997.66666666")), ("fill", 101, 0, D("995.5")),
        ("close", 99, 0, D("995.5")), ("close", 103, 0, D("995.5"))]
    assert [r["target"] for r in log["decisions"]] == [2, 2, 0, 0, 2]
    assert log["orders"][-1]["status"] == "expired"
    assert summary == dict(initial_cash=1000, final_cash=D("994.66666666"),
                           final_equity=D("995.5"), terminal_units=0, net_pnl=D("-4.5"),
                           total_return=D("-0.0045"), fees=2, traded_notional=408,
                           turnover=D("0.408"), average_exposure=D("0.082453864212"),
                           max_drawdown=D("0.005494505495"), fills=2, closes=5,
                           earned=D("1.5"), paid=D("0.66666666"), outstanding=D("0.83333334"))
    for row in log["ledger"]:
        assert row["equity"] == row["cash"] + row["mark"] * row["units"] + row["outstanding"]


@pytest.mark.parametrize("holiday", [False, True])
def test_settle_after_sale_and_non_sessions(holiday):
    config, data = case()
    config["window"]["last"] = "2025-12-08"
    for i in range(6, 10):
        price(data, i, "close", 99 - i)
    if holiday:
        for key in ("bars", "sessions"):
            del data[key][6]
    log, summary = evaluate(config, data)
    assert [(r["action_id"], r["time"][:10]) for r in log["distributions"]
            if r["status"] == "paid"] == [
        ("A", "2025-12-04" if holiday else "2025-12-03"), ("B", "2025-12-08")]
    assert summary["fills"] == 2 and summary["terminal_units"] == 0
    assert summary["final_cash"] == D("995.5") and summary["outstanding"] == 0


@pytest.mark.parametrize("payable,filled", [("2025-12-04", False), ("2025-12-03", True)])
def test_settlement_before_fill_and_buying_power(payable, filled):
    config, data = case()
    config["window"]["last"] = "2025-12-04"
    config["cash"] = "213"
    # Round trip loses 6. Cash 207, claim 1, next buy requires 208.
    data["actions"] = [dict(data["actions"][1], rate="0.5", payable=payable)]
    price(data, 7, "open", "103.5")
    log, summary = evaluate(config, data)
    if filled:
        assert summary["final_cash"] == 0 and summary["fills"] == 3
        assert log["distributions"][-1]["event_id"] < log["fills"][-1]["event_id"]
    else:
        assert summary["final_cash"] == 207 and summary["outstanding"] == 1
        assert summary["fills"] == 2 and summary["fees"] == 2
        assert any(r["reason"] == "insufficient_cash" for r in log["orders"])


def test_exact_distribution_and_split():
    config, data = case()
    config["rule"] = "hold"
    config["parameters"]["units"] = "3"
    data["actions"] = [dict(data["actions"][1], rate="0.00333333"),
                       dict(type="split", effective=data["sessions"][5]["open"], ratio="2")]
    log, summary = evaluate(config, data)
    assert summary["earned"] == summary["paid"] == D("0.00999999")
    assert summary["terminal_units"] == 6
    assert all(r["units"] == 3 for r in log["distributions"])
    split = next(r for r in log["ledger"] if r["event"] == "split")
    assert split["mark"] == 101 and split["outstanding"] == D("0.00999999")


def test_no_stale_cum_mark_or_double_income():
    config, data = case()
    config.update(rule="hold", parameters={"units": "1"}, fee="0")
    data["actions"] = [dict(data["actions"][1], rate="1")]
    for i in range(3, 7):
        for key in ("open", "close"):
            price(data, i, key, 100 if i == 3 else 99)
    log, summary = evaluate(config, data)
    assert all(r["equity"] == 1000 for r in log["ledger"])
    assert summary["paid"] == 1 and summary["final_cash"] == 901


def test_terminal_publication():
    config, data = case()
    original, base = evaluate(config, data)
    data["bars"][6]["available"] = "2025-12-03T21:00:01Z"
    log, summary = evaluate(config, data)
    assert summary == base
    assert log["ledger"] == original["ledger"]
    assert log["decisions"] == original["decisions"][:-1]
    assert log["orders"] == original["orders"][:-2]


def test_publication_past_next_open_via_calculate():
    config, data = case("etf-roll1-hold")
    data["bars"][2]["available"] = "2025-11-28T15:00:00Z"
    log, summary = evaluate(config, data)
    assert log["decisions"][0]["time"] == data["bars"][2]["available"]
    assert log["fills"][0]["time"] == "2025-12-01T14:30:00Z"
    assert summary["final_cash"] == 791 and summary["final_equity"] == 989


@pytest.mark.parametrize("change", ["id", "date", "rate", "payable", "split", "closed", "spot", "v1"])
def test_invalid_actions(change):
    config, data = case()
    action = data["actions"][1]
    if change == "split":
        data["actions"].append(dict(type="split", effective=data["sessions"][4]["open"], ratio="2"))
    elif change == "spot":
        data["instrument"].update(market="spot", timezone="UTC")
    elif change == "v1":
        data["schema"] = "bars-v1"
    else:
        action.update({"id": dict(id="X"), "date": dict(ex_date="2025-11-28"),
                       "rate": dict(rate="0"), "payable": dict(payable="2025-11-30"),
                       "closed": dict(ex_date="2025-11-29")}[change])
    with pytest.raises(ValueError):
        evaluate(config, data)


def test_income_replay(tmp_path):
    output = tmp_path / "run"
    summary = run(ROOT / "dividend-sma3.json", output)
    assert verify(output) == summary
    path = output / "distributions.parquet"
    assert pq.read_table(path).num_rows == 4
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Hash mismatch"):
        verify(output)


@pytest.mark.parametrize("name,index,field,value,marks,cash,notional,exposure,drawdown", [
    ("etf-roll1-sma3", 3, "open", 107, [1000, 993, 989, 986], 986, 416, "0.103933805598", "0.014"),
    ("etf-roll1-sma3", 5, "open", 108, [1000, 1001, 997, 1008], 1008, 422, "0.103101512329", "0.003996003996"),
    ("spot-roll1-hold", 4, "open", 10800, [1000, 1000, 987, 981], 783, 216, "0.102130448119", "0.019"),
    ("spot-roll1-hold", 5, "close", 10100, [1000, 1000, 995, 993], 791, 208, "0.102112273351", "0.007"),
])
def test_reconciled_changes(name, index, field, value, marks, cash, notional, exposure, drawdown):
    config, data = case(name)
    price(data, index, field, value)
    log, summary = evaluate(config, data)
    assert [r["equity"] for r in log["ledger"] if r["event"] == "close"] == marks
    etf = name.startswith("etf")
    pnl = marks[-1] - 1000
    assert summary == dict(initial_cash=1000, final_cash=cash, final_equity=marks[-1],
                           terminal_units=0 if etf else D("0.02"), net_pnl=pnl,
                           total_return=D(pnl)/1000, fees=2 if etf else 1,
                           traded_notional=notional, turnover=D(notional)/1000,
                           average_exposure=D(exposure), max_drawdown=D(drawdown),
                           fills=2 if etf else 1, closes=4)


def test_pending_expires_even_if_last_publication_is_late():
    config, data = case()
    config["window"]["last"] = "2025-12-02"
    data["bars"][4]["available"] = "2025-12-02T15:00:00Z"
    data["bars"][5]["available"] = "2025-12-02T21:00:01Z"
    log, summary = evaluate(config, data)
    assert log["orders"][-1]["status"] == "expired"
    assert log["orders"][-1]["time"] == data["sessions"][5]["close"]
    assert log["orders"][-1]["event_id"] > log["ledger"][-1]["event_id"]
    assert log["decisions"][-1]["session"] == "2025-12-01"
    assert summary["terminal_units"] == 2 and summary["fees"] == 1
    assert summary["outstanding"] == D("1.5")
    assert summary["final_equity"] == D("992.5")


def test_future_action_cannot_change_split_valuation():
    config, data = case()
    data["actions"] = [dict(type="split", effective=data["sessions"][4]["open"], ratio="2")]
    before, _ = evaluate(config, data)
    data["actions"].append(dict(type="dividend", id="later", ex_date="2025-12-03",
                                payable="2025-12-05", rate="1"))
    after, _ = evaluate(config, data)
    cutoff = data["sessions"][6]["open"]
    for key in before:
        assert [r for r in before[key] if r["time"] < cutoff] == [
            r for r in after[key] if r["time"] < cutoff]


def test_payment_and_new_entitlement_on_same_open():
    config, data = case()
    data["actions"][1]["payable"] = "2025-12-01"
    data["actions"].reverse()
    log, _ = evaluate(config, data)
    rows = [r for r in log["distributions"] if r["time"] == "2025-12-02T14:30:00Z"]
    assert [(r["action_id"], r["status"]) for r in rows] == [("A", "paid"), ("B", "earned")]
    assert rows[1]["event_id"] < log["fills"][-1]["event_id"]


def test_warmup_does_not_import_receivables():
    config, data = case()
    data["actions"] = [dict(data["actions"][1], ex_date="2025-11-25")]
    log, summary = evaluate(config, data)
    assert not log["distributions"]
    assert summary["earned"] == summary["paid"] == summary["outstanding"] == 0


def test_one_dollar_not_spendable_before_settlement():
    from quantmind_research.ledger import Account, Dividend

    account = Account(D(10), units=D(1))
    action = Dividend("cash", "2025-12-01", "2025-12-02", D(1))
    assert [s for _, s in account.distributions(action.ex_date, action)] == ["earned"]
    assert not list(account.distributions(action.payable, None))
    assert account.trade(D(2), D(10), D(1), D(0)) is None
    assert (account.cash, account.outstanding, account.fees) == (10, 1, 0)
    assert [s for _, s in account.distributions("2025-12-03", None)] == ["paid"]
    assert account.trade(D(2), D(10), D(1), D(0))["quantity"] == 1
    assert (account.cash, account.outstanding, account.fees) == (0, 0, 1)


def test_same_day_settlements_keep_accrual_order():
    config, data = case()
    data["actions"][2]["payable"] = "2025-12-02"
    data["actions"].reverse()
    log, summary = evaluate(config, data)
    assert [(r["action_id"], r["outstanding"]) for r in log["distributions"]
            if r["status"] == "paid"] == [("A", D("0.83333334")), ("B", 0)]
    assert summary["paid"] == summary["earned"] == D("1.5")
    assert summary["final_cash"] == D("995.5")


def test_exact_product_beyond_eight_digits_under_low_precision():
    from decimal import localcontext

    config, data = case()
    data["instrument"]["lot"] = "0.00000001"
    config.update(rule="hold", parameters={"units": "0.00000001"})
    data["actions"] = [dict(data["actions"][1], rate="0.00000001")]
    with localcontext() as context:
        context.prec = 4
        log, summary = evaluate(config, data)
    assert summary["paid"] == summary["earned"] == D("0.0000000000000001")
    assert summary["final_cash"] == D("998.9999989700000001")
    assert len(log["distributions"]) == 2
