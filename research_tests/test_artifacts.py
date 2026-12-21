import json
import subprocess
import sys
from pathlib import Path

import pytest

from quantmind_research.artifacts import run, verify
from quantmind_research.data import digest, validate

ROOT = Path(__file__).resolve().parents[1] / "fixtures/research"
CONFIG = ROOT / "accounting.json"


@pytest.mark.parametrize("case", ["duplicate", "reverse", "gap", "negative", "ohlc", "nan", "early", "adjustment"])
def test_bad_snapshot(case):
    data = json.loads((ROOT / "three-bars.json").read_bytes())
    bars = data["bars"]
    if case == "duplicate":
        data["sessions"][1] = data["sessions"][0]
        bars[1] = bars[0]
    elif case == "reverse":
        bars.reverse()
        data["sessions"].reverse()
    elif case == "gap":
        bars.pop()
    elif case == "negative":
        bars[0]["volume"] = "-1"
    elif case == "ohlc":
        bars[0]["high"] = "50"
    elif case == "nan":
        bars[0]["open"] = "NaN"
    elif case == "early":
        bars[0]["available"] = data["sessions"][0]["open"]
    else:
        data["instrument"]["adjustment"] = "unknown"
    with pytest.raises(ValueError):
        validate(data)


def test_cli_replay(tmp_path):
    def cli(*args):
        return subprocess.run([sys.executable, "-m", "quantmind_research", *args],
                              text=True, capture_output=True)
    hashes = []
    for folder in (tmp_path/"a", tmp_path/"b"):
        cmd = ("run", "--config", CONFIG, "--out", folder)
        result = cli(*cmd)
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["final_equity"] == "994"
        assert cli("verify", folder).stdout == result.stdout
        assert cli(*cmd).returncode != 0
        hashes.append(json.loads((folder/"manifest.json").read_bytes())["canonical_sha256"])
    assert hashes[0] == hashes[1]
    (folder/"summary.json").write_text("{}")
    assert cli("verify", folder).returncode != 0


def test_replay_compares_rows_after_rehash(tmp_path):
    folder = tmp_path / "run"
    run(CONFIG, folder)
    path = folder/"manifest.json"
    manifest = json.loads(path.read_bytes())
    (folder/"summary.json").write_text("{}")
    manifest["files"]["summary.json"] = digest(b"{}")
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Replay mismatch"):
        verify(folder)


def test_input_integrity_and_allowlist(tmp_path):
    config = json.loads(CONFIG.read_bytes())
    path = tmp_path/"config.json"
    path.write_bytes(CONFIG.read_bytes())
    raw = (ROOT/config["dataset"]).read_bytes()
    (tmp_path/config["dataset"]).write_bytes(raw+b" ")
    assert digest(raw+b" ") != digest(raw)
    with pytest.raises(ValueError, match="Dataset hash"):
        run(path, tmp_path/"bad")
    (tmp_path/config["dataset"]).write_bytes(raw)
    config["rule"] = "custom.py"
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="Unknown rule"):
        run(path, tmp_path/"unsafe")
    with pytest.raises(ValueError, match="Local"):
        run("https://example.invalid/config.json", tmp_path/"remote")


def test_source_fingerprint_and_metadata_separation(tmp_path, monkeypatch):
    from quantmind_research import artifacts
    folder = tmp_path/"run"
    run(CONFIG, folder)
    path = folder/"manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest["environment"]["revision"] = "independent-checkout"
    path.write_text(json.dumps(manifest))
    assert verify(folder)["final_equity"] == 994
    monkeypatch.setattr(artifacts, "__file__", str(tmp_path/"artifacts.py"))
    (tmp_path/"artifacts.py").write_text("changed")
    with pytest.raises(ValueError, match="source changed"):
        verify(folder)


def test_offline_entrypoint(tmp_path):
    # A fresh interpreter disallows Python network operations and checks the import boundary.
    probe = """
import sys, runpy
def guard(event, args):
    if event.startswith('socket.'):
        raise AssertionError(event)
sys.addaudithook(guard)
sys.argv[0] = 'quantmind_research'
runpy.run_module("quantmind_research", run_name="__main__")
forbidden = {'src','langgraph','qdrant_client','psycopg2','langchain_core','openai','sqlalchemy'}
assert not forbidden.intersection(sys.modules)
"""
    for args in (["run", "--config", CONFIG, "--out", tmp_path/"offline"],
                 ["verify", tmp_path/"offline"]):
        subprocess.run([sys.executable, "-B", "-c", probe, *args],
                       env={"PATH": ""}, check=True)


def test_ambient_decimal_precision_does_not_affect_replay(tmp_path):
    from decimal import localcontext
    folder = tmp_path / "example"
    run(ROOT/"spot-roll1-hold.json", folder)
    with localcontext() as ctx:
        ctx.prec = 4
        assert verify(folder)["final_equity"] == 989
