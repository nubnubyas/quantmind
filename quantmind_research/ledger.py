"""Single-currency long-only accounting. No borrowing or partial fills."""
from dataclasses import dataclass, field
from decimal import Context, Decimal as D, ROUND_HALF_EVEN, localcontext


@dataclass(frozen=True)
class Dividend:
    action_id: str
    ex_date: str
    payable: str
    rate: D


@dataclass(frozen=True)
class Claim:
    action: Dividend
    units: D

    @property
    def amount(self):
        return self.units * self.action.rate


@dataclass
class Account:
    cash: D
    units: D = D(0)
    fees: D = D(0)
    claims: list[Claim] = field(default_factory=list)

    @property
    def outstanding(self):
        return sum((claim.amount for claim in self.claims), D(0))

    def distributions(self, session, dividend):
        """Transfer due claims before entitlement and trades. Never mark here."""
        for claim in self.claims.copy():
            if claim.action.payable < session:
                self.claims.remove(claim)
                self.cash += claim.amount
                yield claim, "paid"
        if dividend:
            claim = Claim(dividend, self.units)
            if self.units:
                self.claims.append(claim)
            yield claim, "earned" if self.units else "excluded"

    def mark(self, price):
        return dict(cash=self.cash, units=self.units, mark=price,
                    equity=self.cash + self.units * price + self.outstanding, fees=self.fees)

    def trade(self, target, opening, fee, slippage_bps):
        if target < 0 or target == self.units:
            raise ValueError("Trade requires a different, nonnegative target")
        delta = target - self.units
        side = 1 if delta > 0 else -1
        price = opening * (1 + side * slippage_bps / 10000)
        charge = fee.quantize(D("0.01"), rounding=ROUND_HALF_EVEN)
        remaining = self.cash - delta * price - charge
        if remaining < 0:
            return None
        self.cash, self.units = remaining, target
        self.fees += charge
        return dict(quantity=delta, price=price, fee=charge, notional=abs(delta * price))


def metrics(log, initial):
    """Close samples include the final mark. Initial cash seeds the peak."""
    with localcontext(Context(prec=60)):
        closes = [row for row in log["ledger"] if row["event"] == "close"]
        terminal = closes[-1]
        peak, drawdown, exposure = initial, D(0), D(0)
        for row in closes:
            equity = row["equity"]
            peak = max(peak, equity)
            drawdown = max(drawdown, (peak - equity) / peak)
            if equity:
                exposure += row["units"] * row["mark"] / equity
        notional = sum((row["notional"] for row in log["fills"]), D(0))
        pnl = terminal["equity"] - initial

        def ratio(value):
            return value.quantize(D("0.000000000001"), rounding=ROUND_HALF_EVEN)

        income = {}
        if "distributions" in log:
            def total(status):
                return sum((r["amount"] for r in log["distributions"] if r["status"] == status), D(0))
            income = dict(earned=total("earned"), paid=total("paid"),
                          outstanding=terminal["outstanding"])
        return dict(**income, initial_cash=initial, final_cash=terminal["cash"],
                    final_equity=terminal["equity"], terminal_units=terminal["units"],
                    net_pnl=pnl, total_return=ratio(pnl / initial), fees=terminal["fees"],
                    traded_notional=notional, turnover=ratio(notional / initial),
                    average_exposure=ratio(exposure / len(closes)),
                    max_drawdown=ratio(drawdown), fills=len(log["fills"]), closes=len(closes))
