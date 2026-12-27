"""Local synthetic snapshot contract. All prices are raw, UTC timestamps canonical."""
from datetime import date, datetime, timedelta
from decimal import Context, Decimal as D, localcontext
from hashlib import sha256
import json
import re

from .ledger import Dividend
from .simulation import Bar


def digest(raw):
    return sha256(raw).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def keys(obj, names):
    require(isinstance(obj, dict) and set(obj) == set(names.split()), f"Expected fields {names}")


def number(value):
    require(isinstance(value, str) and re.fullmatch(r"(0|[1-9][0-9]{0,11})(\.[0-9]{1,8})?", value),
            "Expected unsigned decimal string, <=12 whole and 8 fractional digits")
    return D(value)


def timestamp(value):
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    require(datetime.strptime(value, fmt).strftime(fmt) == value, "Noncanonical UTC time")
    return value


def parse(raw):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "Duplicate JSON key")
        return result
    return json.loads(raw, object_pairs_hook=unique)


def validate(snapshot):
    with localcontext(Context(prec=60)):
        return _validate(snapshot)


def _validate(snapshot):
    keys(snapshot, "schema source instrument sessions bars actions")
    require(snapshot["schema"] in ("bars-v1", "bars-v2") and snapshot["source"] == "synthetic",
            "Only synthetic bars-v1 or bars-v2 supported")
    ins = snapshot["instrument"]
    keys(ins, "id market currency timezone tick lot adjustment")
    require(ins["market"] in ("etf", "spot") and ins["currency"] == "USD"
            and ins["adjustment"] == "raw" and ins["id"].startswith("SYN-")
            and ins["timezone"] == ("UTC" if ins["market"] == "spot" else "America/New_York"),
            "Invalid instrument or adjustment")
    tick, lot = number(ins["tick"]), number(ins["lot"])
    require(tick > 0 and lot > 0, "Invalid increments")
    income = snapshot["schema"] == "bars-v2"
    require(not income or ins["market"] == "etf", "Dividend schema requires ETF")
    splits, dividends, ids = {}, {}, set()
    actions = snapshot["actions"]
    require(isinstance(actions, list) and len(actions) <= 8, "Invalid actions")
    for action in actions:
        require(isinstance(action, dict), "Invalid action")
        if income and action.get("type") == "dividend":
            keys(action, "type id ex_date payable rate")
            identifier, ex, payable = action["id"], action["ex_date"], action["payable"]
            rate = number(action["rate"])
            require(isinstance(identifier, str)
                    and identifier.strip() and identifier not in ids and rate > 0,
                    "Invalid dividend or duplicate ID")
            require(all(isinstance(day, str) and date.fromisoformat(day).isoformat() == day
                        for day in (ex, payable)) and ex <= payable and ex not in dividends,
                    "Invalid or duplicate dividend date")
            ids.add(identifier)
            dividends[ex] = Dividend(identifier, ex, payable, rate)
            continue
        keys(action, "type effective ratio")
        effective, ratio = timestamp(action["effective"]), number(action["ratio"])
        require(action["type"] == "split" and ins["market"] == "etf"
                and ratio in (D(2), D("0.5")) and effective not in splits, "Unsupported action")
        splits[effective] = ratio
    schedule, records = snapshot["sessions"], snapshot["bars"]
    require(isinstance(schedule, list) and isinstance(records, list)
            and len(schedule) == len(records) > 0, "Missing or unexpected session")
    seen, bars = set(), []
    for session, row in zip(schedule, records):
        keys(session, "id open close")
        keys(row, "session available open high low close volume")
        name = session["id"]
        require(isinstance(name, str) and name and name not in seen and row["session"] == name,
                "Duplicate, missing or misordered session")
        seen.add(name)
        start, end, available = map(timestamp, (session["open"], session["close"], row["available"]))
        require(start < end <= available and (not bars or (
            bars[-1].closing <= start and bars[-1].available < end)), "Invalid time sequence")
        require(name == start[:10], "Session label must match opening date")
        if ins["market"] == "spot":
            require(start.endswith("T00:00:00Z") and (not bars or start == bars[-1].closing)
                    and datetime.fromisoformat(end) - datetime.fromisoformat(start) == timedelta(days=1),
                    "Expected contiguous UTC spot days")
        else:
            require(start[:10] == end[:10], "Expected intraday ETF session")
        first, high, low, last, volume = (number(row[k]) for k in ("open", "high", "low", "close", "volume"))
        require(volume > 0, "No executable volume")
        require(0 < low <= min(first, last) <= max(first, last) <= high and
                all(x % tick == 0 for x in (first, high, low, last)), "Invalid OHLC or tick")
        require(name not in dividends or start not in splits, "Ambiguous split and dividend")
        bars.append(Bar(name, start, end, available, first, last, splits.pop(start, D(1)),
                        dividends.pop(name, None), income))
    require(not dividends, "Dividend ex-date must be a scheduled session")
    require(not splits, "Split must coincide with a scheduled open")
    return bars


def inputs(config_raw, snapshot_raw):
    config, snapshot = parse(config_raw), parse(snapshot_raw)
    keys(config, "schema dataset dataset_sha256 rule version parameters cash fee slippage_bps timing window")
    require(config["schema"] == "research-v1" and config["version"] == "1"
            and config["timing"] == "strict_next_open", "Unsupported contract")
    require(digest(snapshot_raw) == config["dataset_sha256"], "Dataset hash mismatch")
    bars = validate(snapshot)
    require(number(config["cash"]) > 0 and number(config["slippage_bps"]) < 10000, "Invalid cash or cost")
    number(config["fee"])
    window = config["window"]
    keys(window, "first last warmup")
    names = [b.session for b in bars]
    start, end = names.index(window["first"]), names.index(window["last"])
    count = window["warmup"]
    require(type(count) is int and 0 <= count <= min(2, start) and start <= end,
            "Invalid chronological window")
    if config["rule"] == "fixture":
        require(count == 0, "Fixture cannot warm up")
    elif config["rule"] in ("cash", "hold", "sma3"):
        require(count == 2, "Comparison rules require two warm-up closes")
        # The last open bounds all possible fills, including equal-time spot bars.
        require(bars[end].opening > bars[start].available,
                "No eligible open after the first scored decision")
    return config, snapshot, bars[start-count:end+1]
