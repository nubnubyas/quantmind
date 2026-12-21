"""Replay the shipped evidence and compare the accounting output to the hand fixture."""
import json
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq

from quantmind_research.artifacts import calculate, digest, encode, verify

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples/research"
INPUTS = ROOT / "fixtures/research"


def test_example_artifacts():
    for name in ("accounting", "etf-roll1-sma3", "spot-roll1-hold"):
        verify(EXAMPLES / name)
    rows = pq.ParquetFile(EXAMPLES/"accounting"/"ledger.parquet").read().to_pylist()
    expected = json.loads((INPUTS/"expected.json").read_bytes())
    for row, (event, *values) in zip(rows, expected, strict=True):
        assert row["event"] == event
        assert [Decimal(row[k]) for k in ("cash", "units", "mark", "equity", "fees")] == [
            Decimal(value) for value in values
        ]


def test_published_comparison():
    report = json.loads((EXAMPLES/"windows.json").read_bytes())
    assert len(report) == 18
    for name, published in report.items():
        raw = (INPUTS / (name + ".json")).read_bytes()
        data = (INPUTS / json.loads(raw)["dataset"]).read_bytes()
        log, summary = calculate(raw, data)
        assert published["summary"] == json.loads(encode(summary))
        assert published["canonical_sha256"] == digest(encode([log, summary]))
