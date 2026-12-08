"""The README benchmark table must match what bench/bench.py measures."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))

import bench  # noqa: E402


def test_dataset_size_and_balance():
    records = bench.load()
    assert len(records) >= 200
    labels = [r["label"] for r in records]
    assert sum(labels) >= 80 and labels.count(0) >= 80


def test_readme_table_matches_bench():
    readme = (ROOT / "README.md").read_text()
    block = readme.split(bench.START)[1].split(bench.END)[0].strip()
    assert block == bench.render(bench.evaluate(bench.load()))
