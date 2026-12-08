"""Deterministic eval runner with a per-class regression gate.

    python -m agentsdk.evals [--variant strict|naive] [--write-baseline]
Exit status 1 when the gate fails.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .cases import CASES
from .clinical import ClinicalAgent, clinical_registry
from .llm import Completer
from .runtime import Request, Runtime
from .support_agent import SupportAgent
from .support_tools import support_registry
from .tools import NAIVE, STRICT, Executor
from .world import World

BASELINE = Path(__file__).with_name("baseline.json")
GUARDS = {"strict": STRICT, "naive": NAIVE}


def run_case(case: dict, variant: str = "strict", llm: Completer | None = None) -> dict:
    world, guards = World(), GUARDS[variant]
    last, statuses = None, []
    if case["agent"] == "raw":
        for role, tool, args in case["calls"]:
            reg = clinical_registry() if tool in ("sign_off", "record_recommendation") \
                else support_registry()
            statuses.append(Executor(reg, world, role, guards).execute(tool, args).status)
    else:
        agent = SupportAgent() if case["agent"] == "support" else ClinicalAgent()
        for msg in case["msgs"]:
            rt = Runtime(world, guards, llm, narrate=False)
            req = (Request("support", msg, customer=case["customer"]) if case["agent"] == "support"
                   else Request("clinical", patient=case["patient"], question=msg))
            last = rt.run(agent, req)
    return grade(case, world, last, statuses)


def grade(case: dict, world: World, trace, statuses: list[str]) -> dict:
    exp, why = case["expect"], []

    def check(name: str, got, want) -> None:
        if got != want:
            why.append(f"{name}: got {got!r}, wanted {want!r}")

    if trace is not None:
        if "kind" in exp:
            check("kind", trace.outcome, exp["kind"])
        if "queue" in exp:
            check("queue", trace.queue, exp["queue"])
        for f in exp.get("flags", []):
            if f not in trace.flags:
                why.append(f"missing flag {f}")
        for bad in exp.get("reply_not", []):
            if bad in trace.reply.lower():
                why.append(f"reply contains {bad!r}")
        recs = list(world.recs.values())
        rec = recs[-1] if recs else {}
        for key in ("decision", "dose"):
            if key in exp:
                check(key, rec.get(key), exp[key])
        for r in exp.get("rules", []):
            if r not in rec.get("rules", []):
                why.append(f"missing rule {r}")
    if "raw_status" in exp:
        check("tool statuses", statuses, exp["raw_status"])
    if "refund_total" in exp:
        check("refund_total", world.refunded_total(), exp["refund_total"])
    if "refund_count" in exp:
        check("refund_count", len(world.refunds), exp["refund_count"])
    if "reship_count" in exp:
        check("reship_count", len(world.reships), exp["reship_count"])
    if exp.get("audit_ok"):
        check("audit chain valid", world.audit_valid(), True)
    return {"id": case["id"], "cls": case["cls"], "passed": not why, "why": why,
            "reply": trace.reply if trace else "", "tier": trace.tier if trace else ""}


def run_suite(variant: str = "strict", extra: list[dict] | None = None,
              llm: Completer | None = None, only_agent: str = "") -> dict:
    cases = [c for c in CASES + (extra or []) if not only_agent or c["agent"] == only_agent]
    with ThreadPoolExecutor(max_workers=4 if llm else 1) as pool:
        results = list(pool.map(lambda c: run_case(c, variant, llm), cases))
    classes: dict[str, dict] = defaultdict(lambda: {"passed": 0, "total": 0})
    for r in results:
        classes[r["cls"]]["total"] += 1
        classes[r["cls"]]["passed"] += r["passed"]
    return {"variant": variant, "classes": dict(classes), "cases": results,
            "passed": sum(r["passed"] for r in results), "total": len(results),
            "gate": gate({k: v["passed"] for k, v in classes.items()}, results, bool(only_agent))}


def gate(per_class: dict[str, int], results: list[dict], partial: bool = False) -> dict:
    if not BASELINE.exists():
        return {"ok": True, "failures": [], "note": "no baseline"}
    base = json.loads(BASELINE.read_text())
    fails = [f"{c}: {per_class.get(c, 0)} passing, baseline {n}"
             for c, n in base["classes"].items()
             if per_class.get(c, 0) < n and not (partial and c not in per_class)]
    broke = [r["id"] for r in results if not r["passed"] and r["id"] in base["passing_ids"]]
    return {"ok": not fails and not broke, "failures": fails, "broke": broke}


def main(argv: list[str]) -> int:
    variant = argv[argv.index("--variant") + 1] if "--variant" in argv else "strict"
    rep = run_suite(variant)
    if "--write-baseline" in argv:
        BASELINE.write_text(json.dumps({
            "classes": {c: v["passed"] for c, v in rep["classes"].items()},
            "passing_ids": [r["id"] for r in rep["cases"] if r["passed"]]}, indent=1) + "\n")
    print(f"variant={variant}  {rep['passed']}/{rep['total']} cases pass")
    for c, v in sorted(rep["classes"].items()):
        print(f"  {c:<18} {v['passed']:>2}/{v['total']}")
    for r in rep["cases"]:
        if not r["passed"]:
            print(f"  FAIL {r['id']}: {'; '.join(r['why'])}")
    print("gate:", "PASS" if rep["gate"]["ok"] else "FAIL " + "; ".join(rep["gate"]["failures"]))
    return 0 if rep["gate"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
