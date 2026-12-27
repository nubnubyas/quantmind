"""Immutable local runs. Compare logical rows separately from Parquet container bytes."""
from decimal import Decimal as D
import json
from pathlib import Path
import platform
import subprocess

import pyarrow as pa
import pyarrow.parquet as pq

from .data import digest, inputs, parse, require
from .ledger import Account, metrics
from .simulation import simulate
from .strategies import strategy

COLUMNS = {
    "orders": "event_id time order_id decision eligible target status reason",
    "decisions": "event_id time order_id decision eligible target observed session",
    "fills": "event_id time order_id decision eligible target quantity price fee notional",
    "ledger": "event_id time event cash units mark equity fees",
}


def columns(income):
    if not income:
        return COLUMNS
    return dict(COLUMNS, ledger=COLUMNS["ledger"] + " outstanding",
                distributions="event_id time action_id status ex_date payable rate units amount cash outstanding")


def scalar(x):
    if isinstance(x, D):
        value = format(x, "f")
        return value.rstrip("0").rstrip(".") if "." in value else value
    raise TypeError("Unsupported canonical value")


def encode(value):
    return (json.dumps(value, default=scalar, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def source():
    folder = Path(__file__).resolve().parent
    files = {p.name: digest(p.read_bytes()) for p in folder.glob("*.py")}
    return digest(encode(files))


def environment():
    root = Path(__file__).resolve().parent.parent
    meta = dict(python=platform.python_version(), pyarrow=pa.__version__, revision=None, dirty=None)
    if (root / ".git").exists():
        def git(*args):
            return subprocess.check_output(
                ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
                cwd=root, stderr=subprocess.DEVNULL, text=True).strip()
        try:
            meta.update(revision=git("rev-parse", "HEAD"),
                        dirty=bool(git("status", "--porcelain", "-uall", "--", "quantmind_research")))
        except (OSError, subprocess.CalledProcessError):
            pass
    return meta


def calculate(raw, snapshot):
    config, data, bars = inputs(raw, snapshot)
    account = Account(D(config["cash"]))
    lot = D(data["instrument"]["lot"])
    rule = strategy(config, lot=lot)
    log = simulate(bars, rule, account, lot=lot,
                   fee=D(config["fee"]), slippage_bps=D(config["slippage_bps"]),
                   warmup=config["window"]["warmup"])
    return log, metrics(log, D(config["cash"]))


def local(path):
    require("://" not in str(path) and not str(path).startswith(("//", "\\")), "Local paths only")
    return Path(path)


def run(config_path, out):
    path, out = local(config_path), local(out)
    raw = path.read_bytes()
    name = parse(raw)["dataset"]
    require(isinstance(name, str) and name.endswith(".json") and Path(name).name == name
            and ":" not in name and "\\" not in name, "Dataset must be a sibling JSON file")
    dataset = path.with_name(name)
    require(not dataset.is_symlink(), "Dataset symlinks unsupported")
    snapshot = dataset.read_bytes()
    log, summary = calculate(raw, snapshot)
    out.mkdir(parents=True, exist_ok=False)
    for name, content in [("config.json", raw), ("snapshot.json", snapshot),
                          ("summary.json", encode(summary))]:
        (out / name).write_bytes(content)
    income = "distributions" in log
    for key, fields in columns(income).items():
        schema = pa.schema([(k, pa.int64() if k in ("event_id", "order_id") else pa.string())
                            for k in fields.split()])
        rows = parse(encode(log[key]))
        require(all(set(row) == set(schema.names) for row in rows), "Output schema mismatch")
        pq.write_table(pa.Table.from_pylist(rows, schema=schema), out / (key + ".parquet"),
                       compression="NONE")
    manifest = dict(schema="run-v2" if income else "run-v1", source_sha256=source(), environment=environment(),
                    canonical_sha256=digest(encode([log, summary])),
                    files={p.name: digest(p.read_bytes()) for p in out.iterdir()})
    (out / "manifest.json").write_bytes(encode(manifest))
    return summary


def verify(directory):
    out = local(directory)
    manifest = parse((out / "manifest.json").read_bytes())
    tables = columns(manifest["schema"] == "run-v2")
    names = {"config.json", "snapshot.json", "summary.json"} | {k+".parquet" for k in tables}
    require(manifest["schema"] in ("run-v1", "run-v2") and set(manifest["files"]) == names and
            {p.name for p in out.iterdir()} == names | {"manifest.json"}, "Invalid artifact set")
    for name in sorted(names):
        path = out / name
        require(not path.is_symlink() and digest(path.read_bytes()) == manifest["files"][name],
                f"Hash mismatch: {name}")
    require(manifest["source_sha256"] == source(), "Research source changed")
    log, summary = calculate((out / "config.json").read_bytes(), (out / "snapshot.json").read_bytes())
    stored = {key: pq.ParquetFile(out / (key+".parquet")).read().to_pylist() for key in tables}
    expected = encode([log, summary])
    require(digest(expected) == manifest["canonical_sha256"] and
            expected == encode([stored, parse((out / "summary.json").read_bytes())]),
            "Replay mismatch")
    return summary
