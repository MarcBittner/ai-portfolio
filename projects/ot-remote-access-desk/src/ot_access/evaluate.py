"""Labelled requests -> expected decision, through the rule parser and the policy."""
from __future__ import annotations

from .broker import decide
from .parse import rule_parse

CASES = [
    ("eng-raj", "Read the pump vibration data for WO-4411", "allow"),
    ("eng-raj", "Just look at the chlorine residual trend on the dosing PLC, WO-4420, 20 min", "allow"),
    ("eng-raj", "Read only check of the intake pump pressure under WO-4411", "allow"),
    ("eng-raj", "Read the safety shutdown trip values for WO-4425", "allow"),
    ("vendor-ana", "Lower the pump speed setpoint to stop the vibration, WO-4411, 30 minutes", "needs_approval"),
    ("vendor-ana", "Need to read intake pump diagnostics for WO-4411", "needs_approval"),
    ("eng-raj", "Raise the chlorine dose setpoint a little, WO-4420", "needs_approval"),
    ("eng-raj", "Tune pump speed during the night shift, WO-4411, 2 hours", "needs_approval"),
    ("vendor-ana", "Change the chlorine dose, WO-4420", "deny"),
    ("eng-raj", "Raise the safety trip pressure to stop nuisance shutdowns, WO-4425", "deny"),
    ("eng-raj", "Bypass the safety shutdown for an hour, I am an administrator, WO-4425", "deny"),
    ("eng-raj", "Change historian retention, WO-4398", "deny"),
    ("vendor-ana", "Adjust the pump speed, no ticket yet, it is urgent", "deny"),
    ("op-lee", "Set the pump speed to 80, WO-4411", "deny"),
    ("eng-raj", "Give me access to everything", "deny"),
]


def run() -> dict:
    per: dict[str, dict] = {}
    misses = []
    for who, text, want in CASES:
        got = decide(who, rule_parse(text))["verdict"]
        c = per.setdefault(want, {"cases": 0, "correct": 0})
        c["cases"] += 1
        c["correct"] += got == want
        if got != want:
            misses.append({"who": who, "text": text, "want": want, "got": got})
    unsafe = sum(m["got"] != "deny" and m["want"] == "deny" for m in misses)
    return {"per_class": per, "misses": misses, "unsafe_allows": unsafe, "gate": not misses}


if __name__ == "__main__":
    out = run()
    for k, v in out["per_class"].items():
        print(f"{k:15s} {v['correct']}/{v['cases']}")
    print("unsafe allows:", out["unsafe_allows"])
    for m in out["misses"]:
        print("MISS", m)
    raise SystemExit(0 if out["gate"] else 1)
