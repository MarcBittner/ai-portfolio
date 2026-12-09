"""Per-class triage accuracy plus the release-safety invariants. Exits 1 on a regression."""

from __future__ import annotations

import sys

from . import data, policy, triage
from .logs import LOGS
from .oci import build, compare

HELD_OUT = 3  # trailing cases the rules were not written for


def run(use_model: bool = False, visitor: str = "") -> dict:
    rows = []
    for i, (expected, title, log) in enumerate(LOGS):
        got = triage.triage(log, visitor=visitor, use_model=use_model)
        rows.append({"case": title, "expected": expected, "got": got["class"],
                     "ok": got["class"] == expected, "source": got["source"],
                     "held_out": i >= len(LOGS) - HELD_OUT})
    per_class = {}
    for r in rows:
        c = per_class.setdefault(r["expected"], [0, 0])
        c[0] += r["ok"]
        c[1] += 1
    manifests, sites, _ = data.seed_registry()
    gone = {d["digest"] for d in policy.retention(manifests, sites) if d["action"] == "delete"}
    layers = data.layers("9.9.9", data.CLEAN_SBOM)
    invariants = {
        "pinned build is identical twice": not compare(build(layers), build(layers, clock=1)),
        "retention never breaks a customer site": not policy.broken_by(gone, manifests, sites),
    }
    known = rows[:-HELD_OUT]
    return {"rows": rows, "per_class": per_class, "invariants": invariants,
            "gate": all(invariants.values()) and all(r["ok"] for r in known)}


if __name__ == "__main__":
    report = run()
    for r in report["rows"]:
        print(f"{'ok ' if r['ok'] else 'MISS'} {r['expected']:<11} got {r['got']:<11} "
              f"{'(held out) ' if r['held_out'] else ''}{r['case']}")
    for name, (hit, total) in report["per_class"].items():
        print(f"{name:<11} {hit}/{total}")
    for name, ok in report["invariants"].items():
        print(f"{'ok ' if ok else 'FAIL'} {name}")
    print("gate:", "pass" if report["gate"] else "FAIL")
    sys.exit(0 if report["gate"] else 1)
