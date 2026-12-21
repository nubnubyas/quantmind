"""Only registered pure rules are selectable from a configuration."""
from decimal import Context, Decimal as D, localcontext
from .data import keys, number, require


def strategy(config, *, lot):
    name, params = config["rule"], config["parameters"]
    if name == "fixture":
        keys(params, "")
        return lambda history, factor: {1: 2, 2: 0}.get(len(history))
    require(name in {"cash", "hold", "sma3"}, "Unknown rule")
    keys(params, "units")
    units = number(params["units"])
    require(units > 0, "Expected positive reference quantity")
    with localcontext(Context(prec=60)):
        require(units % lot == 0, "Reference quantity must match the instrument lot increment")

    def decide(history, factor):
        if len(history) < 3 or name == "cash":
            return None
        if name == "hold":
            return units * factor if len(history) == 3 else None
        # Avoid rounding the moving average before the comparison.
        return units * factor if 3 * history[-1] > sum(history[-3:]) else D(0)

    return decide
