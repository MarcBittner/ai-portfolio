"""Run the graph on all 60 faults for each choice of reader and score the result against the right answers.

This is the only code that reads the right answers. It writes the counts the page shows.
"""

import json
import os
from pathlib import Path

from faultpart import graph, readers

ROOT = Path(__file__).resolve().parents[1]
CHOICES = ("small", "large", "cascade")
IN_USE = "large"


def other_range(result, fault, world):
    machine = world.machines.get(fault["serial"])
    pages = {p.page_id: p for p in world.pages + world.bulletins}
    return any(
        pages[i].machine_type != machine.machine_type
        or not pages[i].serial_from <= machine.number <= pages[i].serial_to
        for i in result["handed"]
    )


def score(choice, key):
    from faultpart.world import build

    rows, total_cost = [], 0.0
    for right in key:
        result = graph.run(right["n"], choice)
        tries = result["attempts"]
        cost = sum(readers.cost(a["model"], result["prompt"], a["reply"]) for a in tries)
        total_cost += cost
        part, outcome = result["part"], result["outcome"]
        first = tries[-1]["answer"] if tries else None
        rows.append({
            "n": right["n"], "outcome": outcome, "part": part,
            "right": outcome != "person" and part == right["part"],
            "wrong_part": part is not None and part != right["part"],
            "passed_wrong": outcome == "answer" and part != right["part"],
            "failed": sorted({f for a in tries for f in a["failed"]}),
            "asked_twice": len(tries) == 2,
            "page_given": right["page"] in result["handed"] if right["page"] and tries else None,
            "read_right": bool(first) and first["part"] == right["part"],
            "other_range": bool(tries) and other_range(result, graph.FAULTS[right["n"]], build()),
        })
    found = [r for r in rows if r["page_given"] is not None]
    return {
        "right": sum(r["right"] for r in rows),
        "wrong_part": sum(r["wrong_part"] for r in rows),
        "to_person": sum(r["outcome"] == "person" for r in rows),
        "missed": sum(not r["right"] and not r["wrong_part"] and r["outcome"] != "person" for r in rows),
        "passed_wrong": sum(r["passed_wrong"] for r in rows),
        "cost_per_1000": round(total_cost / len(rows) * 1000, 4),
        "page_wanted": len(found),
        "page_given": sum(r["page_given"] for r in found),
        "part_read": sum(r["read_right"] for r in found if r["page_given"]),
        "other_range_pages": sum(r["other_range"] for r in rows),
        "caught": {c: sum(c in r["failed"] for r in rows)
                   for c in ("exists", "fits", "current", "quote", "page", "bulletin", "form")},
        "rows": rows,
    }


def evaluate():
    graph.TIMEOUT = float(os.environ.get("ASK_TIMEOUT", "1.0"))
    key = json.loads((ROOT / "evalkey" / "answers.json").read_text())
    out = {"faults": len(key), "in_use": IN_USE, "choices": {c: score(c, key) for c in CHOICES}}
    base = out["choices"][IN_USE]["right"]
    for scores in out["choices"].values():
        scores["released"] = scores["wrong_part"] == 0 and scores["right"] >= base
    return out


if __name__ == "__main__":
    result = evaluate()
    (readers.DATA / "evaluation.json").write_text(json.dumps(result, indent=1) + "\n")
    for name, s in result["choices"].items():
        print(name, {k: v for k, v in s.items() if k != "rows"})
    for name, s in result["choices"].items():
        print(name, [(r["n"], r["outcome"], r["part"]) for r in s["rows"] if not r["right"]])
