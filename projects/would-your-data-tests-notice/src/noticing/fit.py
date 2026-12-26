"""Tries each drawn test on the good loads and on each planted mistake.

That is thousands of queries, too slow for the first visitor of a sleeping demo, so the result is kept in fitting.json.
A test compares the file with a fresh run. Write it again with: python -m noticing.fit
"""
import json
from pathlib import Path

from .candidates import cost_order, draw
from .checks import Test
from .programs import PROGRAMS, Program
from .warehouse import Warehouse

FILE = Path(__file__).parent / "programs" / "fitting.json"


def fresh(p: Program) -> dict:
    w = Warehouse(p)
    fitting, tried, wolf = [], 0, 0
    for t in draw(w.con, w.columns, w.good, ("county_code", "county_name")):
        tried += 1
        if any(w.failures(t, s) for s in w.good[1:]):
            wolf += 1
            continue
        mask = sum(1 << i for i, f in enumerate(p.faults) if w.failures(t, w.bad[f.id]))
        if mask:
            fitting.append((t, mask))
    fitting.sort(key=lambda x: cost_order(x[0]))
    return {"tried": tried, "wolf": wolf, "tests": [{"kind": t.kind, "table": t.table, "column": t.column, "args": _plain(t), "mask": m} for t, m in fitting]}


def _plain(t: Test) -> dict:
    return {k: list(v) if isinstance(v, tuple) else v for k, v in t.args}


def stored(program: str) -> tuple[list[tuple[Test, int]], tuple[int, int]]:
    x = json.loads(FILE.read_text(encoding="utf-8"))[program]
    tests = [(Test(t["kind"], t["table"], t["column"], tuple((k, tuple(v) if isinstance(v, list) else v) for k, v in t["args"].items())), t["mask"]) for t in x["tests"]]
    return tests, (x["tried"], x["wolf"])


if __name__ == "__main__":
    FILE.write_text(json.dumps({p.id: fresh(p) for p in PROGRAMS}, indent=1) + "\n", encoding="utf-8")
