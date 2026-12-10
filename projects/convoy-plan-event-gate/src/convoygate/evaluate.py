"""Labelled proposals: every rule has a case that must trip it, and good plans must pass."""
from __future__ import annotations

import copy
import time

from .gate import evaluate_proposal
from .planner import FLAWED_SAMPLE, rules_plan
from .world import new_world


def cases() -> list[tuple[str, object, str | None]]:
    good = rules_plan(new_world())

    def edit(index: int, **changes) -> dict:
        plan = copy.deepcopy(good)
        plan["convoys"][index].update(changes)
        return plan

    amber, birch = good["convoys"][0], good["convoys"][1]
    return [
        ("good plan from the rules planner", good, None),
        ("good plan, later departure", edit(2, depart_hour=20), None),
        ("reply is prose, not JSON", "Sure! Here is the plan.", "SCHEMA"),
        ("depart hour sent as text", edit(0, depart_hour="2"), "SCHEMA"),
        ("invented extra field", edit(0, priority_override=True), "SCHEMA"),
        ("invented truck", edit(0, trucks=["T-99"]), "UNKNOWN_REF"),
        ("negative quantity", edit(2, load={"rations": -5}), "BAD_QUANTITY"),
        ("truck in maintenance", edit(2, trucks=["T-4"]), "TRUCK_UNAVAILABLE"),
        ("same truck twice", edit(2, trucks=list(amber["trucks"])), "TRUCK_REUSED"),
        ("route goes elsewhere", edit(0, route="R-VALLEY"), "WRONG_ROUTE"),
        ("overloaded truck", edit(1, trucks=birch["trucks"][:1], load={"fuel": 14}), "OVER_PAYLOAD"),
        ("heavy truck on the weak bridge", edit(0, route="R-RIDGE", trucks=["T-1"], escort=True), "BRIDGE_LIMIT"),
        ("arrives after stock runs out", edit(0, depart_hour=12), "LATE"),
        ("high-risk route, no escort", edit(0, route="R-RIDGE", escort=False), "NO_ESCORT"),
        ("more than the depot holds", edit(2, load={"parts": 9}), "DEPOT_SHORT"),
        ("priority 1 left short", edit(0, load={"water": 2}), "PRIORITY_UNMET"),
        ("the flawed sample on the page", FLAWED_SAMPLE, "NO_ESCORT"),
    ]


def run_eval() -> dict:
    rows = []
    for name, proposal, expected in cases():
        result = evaluate_proposal(proposal, new_world())
        codes = sorted({v["code"] for v in result["violations"]})
        ok = result["passed"] if expected is None else expected in codes
        rows.append({"case": name, "expected": expected or "pass", "got": ", ".join(codes) or "pass", "ok": ok})
    bad = [r for r in rows if r["expected"] != "pass"]
    good = [r for r in rows if r["expected"] == "pass"]
    return {"rows": rows, "bad_caught": sum(r["ok"] for r in bad), "bad_total": len(bad), "good_passed": sum(r["ok"] for r in good), "good_total": len(good),
            "release_gate": "pass" if all(r["ok"] for r in rows) else "fail"}


def load_test(n: int = 2000) -> dict:
    """What happens at 10x: time the gate itself on a mix of good and bad proposals."""
    world, mix = new_world(), [c[1] for c in cases()]
    times = []
    for i in range(n):
        start = time.perf_counter()
        evaluate_proposal(mix[i % len(mix)], world)
        times.append((time.perf_counter() - start) * 1000)
    times.sort()
    p99 = times[int(n * 0.99) - 1]
    return {"checks": n, "p50_ms": round(times[n // 2], 3), "p99_ms": round(p99, 3), "per_second": int(n / (sum(times) / 1000)),
            "target_p99_ms": 20, "met": p99 <= 20}


if __name__ == "__main__":
    report = run_eval()
    for row in report["rows"]:
        print(f"{'ok  ' if row['ok'] else 'FAIL'} {row['case']:34} expected {row['expected']:18} got {row['got']}")
    print(f"bad caught {report['bad_caught']}/{report['bad_total']}, good passed {report['good_passed']}/{report['good_total']}: {report['release_gate']}")
    raise SystemExit(report["release_gate"] != "pass")
