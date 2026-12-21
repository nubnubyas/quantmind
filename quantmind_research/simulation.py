"""Deterministic one-instrument event loop."""
from bisect import bisect_right
from dataclasses import dataclass
from decimal import Decimal as D, Context, localcontext


@dataclass(frozen=True)
class Bar:
    session: str
    opening: str
    closing: str
    available: str
    first: D
    last: D
    split: D = D(1)


def simulate(bars, rule, account, *, lot=D(1), fee=D(1), slippage_bps=D(0), warmup=0):
    if not 0 <= warmup < len(bars) or lot <= 0 or fee < 0 or not 0 <= slippage_bps < 10000:
        raise ValueError("Invalid simulation settings")
    with localcontext(Context(prec=60)):
        return _events(bars, rule, account, lot, fee, slippage_bps, warmup)


def _events(bars, rule, account, lot, fee, slippage_bps, warmup):
    log = {key: [] for key in ("decisions", "orders", "fills", "ledger")}
    history = []
    openings = [b.opening for b in bars]
    factor = D(1)
    horizon = bars[-1].closing
    pending = None
    sequence = 0

    def emit(table, time, **fields):
        nonlocal sequence
        sequence += 1
        log[table].append(dict(event_id=sequence, time=time, **fields))

    def status(order, time, state, reason=""):
        emit("orders", time, **order, status=state, reason=reason)

    events = [(time, priority, i) for i, b in enumerate(bars)
              for priority, time in enumerate((b.closing, b.opening, b.available))]
    # At a shared instant: mark previous close, process open, then publish information.
    for time, priority, i in sorted(events):
        if time > horizon:
            break
        bar = bars[i]
        if priority == 0:
            if i >= warmup:
                emit("ledger", time, event="close", **account.mark(bar.last))
        elif priority == 1:
            if bar.split != 1:
                history = [price / bar.split for price in history]
                if i > warmup:
                    factor *= bar.split
                    units = account.units * bar.split
                    target = pending["target"] * bar.split if pending else D(0)
                    if units % lot or target % lot:
                        raise ValueError("Split requires unsupported fractional residual")
                    account.units = units
                    emit("ledger", time, event="split", **account.mark(bars[i-1].last / bar.split))
                    if pending:
                        pending = dict(pending, target=target)
                        status(pending, time, "adjusted", "split")
            if pending is None or time <= pending["decision"]:
                continue
            order, pending = pending, None
            fill = account.trade(order["target"], bar.first, fee, slippage_bps)
            if fill is None:
                status(order, time, "rejected", "insufficient_cash")
                continue
            status(order, time, "filled")
            emit("fills", time, **order, **fill)
            emit("ledger", time, event="fill", **account.mark(bar.first))
        else:
            # A delayed pre-split close can be published after the next open.
            price = bar.last
            if i + 1 < len(bars) and bars[i+1].opening <= time:
                price /= bars[i+1].split
            history.append(price)
            if i < warmup:
                continue
            target = rule(tuple(history), factor)
            if target is None:
                continue
            target = D(target)
            index = bisect_right(openings, time)
            eligible = openings[index] if index < len(openings) else None
            order = dict(order_id=len(log["decisions"]) + 1, decision=time,
                         eligible=eligible, target=target)
            emit("decisions", time, **order, observed=bar.closing, session=bar.session)
            # Even a rejected revision withdraws the old instruction.
            if pending:
                status(pending, time, "cancelled" if target == account.units else "replaced")
                pending = None
            if target < 0 or target % lot:
                status(order, time, "rejected", "short" if target < 0 else "invalid_lot")
                continue
            if target == account.units:
                status(order, time, "cancelled", "already_at_target")
            else:
                pending = order
                status(order, time, "pending")
    if pending:
        status(pending, bars[-1].closing, "expired", "window_end")
    return log
