"""The README benchmark table must match what bench/bench.py measures."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))

import bench  # noqa: E402


def test_dataset_size_and_negatives():
    records = bench.load()
    assert len(records) >= 150
    assert sum(len(r["entities"]) for r in records) >= 300
    assert any(not r["entities"] for r in records)


def test_spans_match_text():
    for r in bench.load():
        for e in r["entities"]:
            assert 0 <= e["start"] < e["end"] <= len(r["text"])


def test_readme_table_matches_bench():
    readme = (ROOT / "README.md").read_text()
    block = readme.split(bench.START)[1].split(bench.END)[0].strip()
    assert block == bench.render(bench.evaluate(bench.load()))
