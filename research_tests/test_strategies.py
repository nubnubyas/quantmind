from decimal import Decimal as D

from quantmind_research.ledger import Account, metrics
from quantmind_research.simulation import Bar, simulate
from quantmind_research.strategies import strategy
from test_accounting import run


def rule(name, units="2", *, lot=D(1)):
    return strategy({"rule": name, "parameters": {"units": units}}, lot=lot)


def bars(values):
    return [Bar(str(i), i*2, i*2+1, i*2+1, D(x), D(x)) for i, x in enumerate(values)]


def test_exact_statistics():
    stats = metrics(run(), D(1000))
    assert stats["net_pnl"] == -6 and stats["total_return"] == D("-0.006")
    assert stats["fees"] == 2 and stats["traded_notional"] == 408
    assert stats["turnover"] == D("0.408")
    assert stats["average_exposure"] == round(D(210)/1003/3, 12)
    assert stats["max_drawdown"] == round(D(9)/1003, 12)


def test_fractional_lot_and_terminal_mark():
    log = simulate(bars([100, 110, 120, 140, 80]), rule("hold", "0.125", lot=D("0.001")),
                   Account(D(1000)), lot=D("0.001"))
    stats = metrics(log, D(1000))
    assert stats["terminal_units"] == D("0.125")
    assert stats["traded_notional"] == D("17.50")
    assert stats["final_cash"] == D("981.5") and stats["final_equity"] == D("991.5")
    assert stats["max_drawdown"] == D("0.0085")
    assert len(log["fills"]) == 1


def test_no_trade():
    log = simulate(bars([200, 200, 210, 190]), rule("cash"), Account(D(1000)))
    stats = metrics(log, D(1000))
    for key in ("total_return", "fees", "turnover", "average_exposure", "max_drawdown"):
        assert stats[key] == 0
    assert not log["decisions"]


def test_sma_warmup_equality_and_exit():
    signal = rule("sma3")
    assert signal((100, 110), 1) is None
    assert signal((100, 120, 110), 1) == 0
    log = simulate(bars([100, 110, 120, 90, 80]), signal, Account(D(1000)))
    assert [(row["time"], row["quantity"]) for row in log["fills"]] == [(6, 2), (8, -2)]
    assert log["ledger"][-1]["cash"] == 978


def test_no_future_price_dependency():
    def replay(last):
        return simulate(bars([100, 110, 120, 115, last]), rule("sma3"), Account(D(1000)))
    a, b = replay(90), replay(140)
    for table in a:
        assert [r for r in a[table] if r["time"] < 8] == [r for r in b[table] if r["time"] < 8]


def test_fee_and_slippage_stress():
    base, stress = metrics(run(), D(1000)), metrics(run(fee=D(2), slippage_bps=D(100)), D(1000))
    assert stress["net_pnl"] == base["net_pnl"] - D("6.08")
