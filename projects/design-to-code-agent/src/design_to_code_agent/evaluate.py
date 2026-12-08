"""Eval: run a planner over the labelled cases and score what would actually be applied."""

from __future__ import annotations

import sys
from collections import defaultdict

from . import ops, planner
from .evalset import CASES, Case
from .jsx import dumps, parse
from .sample import SAMPLE_SOURCE

GATE = {
    "edit": 1.0,
    "insert": 1.0,
    "remove": 1.0,
    "multi": 1.0,
    "boundary": 1.0,
    "abstain": 1.0,
    "paraphrase": 0.6,
}


def key(op: dict) -> tuple:
    k = op["kind"]
    if k == "set_prop":
        return (k, op["node"], op["prop"], op["value"])
    if k == "set_text":
        return (k, op["node"], op["text"])
    if k == "insert":
        return (k, op["parent"], op["tag"], op.get("text", "") if op["tag"] != "Input" else "")
    return (k, op["node"])


def run_case(case: Case, plan_fn) -> dict:
    root = parse(SAMPLE_SOURCE)
    plan = plan_fn(root, case.prompt)
    applied, blocked, tree = [], [], root
    for op in plan.ops:
        res = ops.apply(tree, op, case.role)
        if res.ok:
            applied.append(key(op))
            tree = res.root
        else:
            blocked.append(res.code)
    reparsed = parse(dumps(tree))
    ok = sorted(map(repr, applied)) == sorted(map(repr, case.expect)) and sorted(blocked) == sorted(
        case.blocked
    )
    return {
        "cls": case.cls,
        "prompt": case.prompt,
        "ok": ok,
        "applied": [list(a) for a in applied],
        "blocked": blocked,
        "valid_tree": dumps(reparsed) == dumps(tree),
        "planner": plan.kind,
        "tier": plan.tier,
    }


def evaluate(plan_fn=planner.plan_rules, cases: list[Case] | None = None) -> dict:
    rows = [run_case(c, plan_fn) for c in (cases or CASES)]
    by: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        by[r["cls"]].append(r["ok"])
    classes = {
        c: {"n": len(v), "passed": sum(v), "accuracy": round(sum(v) / len(v), 3)} for c, v in by.items()
    }
    gate_ok = all(classes[c]["accuracy"] >= GATE.get(c, 1.0) for c in classes) and all(
        r["valid_tree"] for r in rows
    )
    return {
        "classes": classes,
        "rows": rows,
        "gate": {"required": GATE, "passed": gate_ok},
        "total": {"n": len(rows), "passed": sum(r["ok"] for r in rows)},
    }


def main() -> int:
    rep = evaluate()
    for c, m in rep["classes"].items():
        print(f"{c:9} {m['passed']}/{m['n']}  accuracy {m['accuracy']:.3f}")
    for r in rep["rows"]:
        if not r["ok"]:
            print("FAIL", r["cls"], r["prompt"], r["applied"], r["blocked"])
    print("gate:", "PASS" if rep["gate"]["passed"] else "FAIL")
    return 0 if rep["gate"]["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
