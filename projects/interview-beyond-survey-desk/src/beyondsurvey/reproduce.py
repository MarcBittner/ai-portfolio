"""Works the figures out again from the saved table: python -m beyondsurvey.reproduce coded-interviews.csv"""
from __future__ import annotations

import argparse
import csv

from .coder import Reason
from .ledger import Row, Settings, build


def load(path: str) -> tuple[list[Row], list[Reason]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        lines = list(csv.DictReader(f))
    ids = [c.removeprefix("said_") for c in lines[0] if c.startswith("said_")]
    book = [Reason(i, i, any(x[f"ticked_{i}"] for x in lines), (i,)) for i in ids]
    rows = [Row(x["respondent"], x["panel"], x["order"], float(x["weight"]), x["topic"], {},
                {i for i in ids if x[f"ticked_{i}"] == "1"}, {i: x[f"said_{i}"] for i in ids if x[f"said_{i}"]},
                int(x["follow_ups"]), int(x["words"])) for x in lines]
    return rows, book


def main(argv: list[str] | None = None) -> None:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("table")
    a.add_argument("--floor", type=float, default=5, help="smallest share worth reporting, in percent")
    a.add_argument("--one-test", action="store_true", help="do not correct for the number of reasons")
    o = a.parse_args(argv)
    rows, book = load(o.table)
    out = build(rows, book, Settings(o.floor / 100, not o.one_test))
    print("reason,counted,without_named,before_survey," + ",".join(out["panels"]) + ",verdict")
    for r in out["reasons"]:
        shares = [r["steps"][k]["p"] for k in ("all", "own", "first")] + [p["p"] for p in r["panels"]]
        print(",".join([r["id"], *("" if p is None else f"{100 * p:.1f}" for p in shares), r["verdict"]]))


if __name__ == "__main__":
    main()
