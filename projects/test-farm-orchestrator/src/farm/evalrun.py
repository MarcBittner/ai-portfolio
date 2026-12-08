"""Offline eval: detectors and planner against the problems planted in the seed, plus
independent invariants checked on the planner's output. No model involved."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

from farm.data import seed_pools
from farm.detect import detect, noisy_tests
from farm.flaky import history
from farm.planner import Session, apply_ops
from farm.report import grounded
from farm.sim import simulate

PLANTED = {("cold-start-tax", "chromium-linux"), ("queue-bottleneck", "ios-sim"),
           ("idle-capacity", "gpu-visual"), ("flaky-image", "chromium-linux"),
           ("flaky-density", "android-emu")}
NOISY_KEY = {"offline_sync", "search_facets"}
FLOORS = {"finding_recall": 1.0, "finding_precision": 1.0, "failure_drop": 0.6,
          "residual_findings": 0}


def run() -> dict:
    s = Session()
    found = {(f["id"], f["pool"]) for f in s.analyze()}
    tp = len(found & PLANTED)
    before_pools = copy.deepcopy(s.pools)
    fails_before = sum(r.failed for r in history(s.pools))
    minimal = True
    for c in s.changes.values():
        if c.resolves[0] in ("queue-bottleneck", "cold-start-tax"):
            op = c.ops[0]
            p = next(x for x in before_pools if x.name == op["pool"])
            probe = copy.deepcopy(p)
            apply_ops([probe], [{**op, "to": op["to"] - 1}])
            minimal &= simulate(probe)["wait_p95_s"] > p.wait_slo_s
        s.approve(c.id)
        s.apply(c.id)
    residual = detect(s.pools)
    slo_met = all(simulate(p)["wait_p95_s"] <= p.wait_slo_s for p in s.pools)
    fails_after = sum(r.failed for r in history(s.pools))
    s2 = Session()
    s2.analyze()
    big = s2.propose("chromium-linux", "slots_per_worker", "4")
    gate_blocks = not big.blast["ok"]
    try:
        s2.approve(big.id)
        approve_blocked = False
    except PermissionError:
        approve_blocked = True
    try:
        s2.apply("C1")
        apply_needs_approval = False
    except PermissionError:
        apply_needs_approval = True
    bad = "Roll chromium-linux back to chromium-999 to cut 4242 failures."
    reject, _ = grounded(bad, "chromium-linux chromium-124 50 runs", s.pools, set())
    return {
        "finding_recall": round(tp / len(PLANTED), 3),
        "finding_precision": round(tp / len(found), 3),
        "noisy_not_clustered": set(noisy_tests(seed_pools())) == NOISY_KEY,
        "slo_met_after": slo_met,
        "capacity_changes_minimal": minimal,
        "residual_findings": len(residual),
        "failures_before": fails_before,
        "failures_after": fails_after,
        "failure_drop": round(1 - fails_after / fails_before, 3),
        "oversized_change_blocked": gate_blocks and approve_blocked,
        "apply_requires_approval": apply_needs_approval,
        "ungrounded_text_rejected": not reject,
    }


def check(r: dict) -> list[str]:
    bad = []
    for k in ("finding_recall", "finding_precision", "failure_drop"):
        if r[k] < FLOORS[k]:
            bad.append(f"{k} {r[k]} < {FLOORS[k]}")
    if r["residual_findings"] > FLOORS["residual_findings"]:
        bad.append(f"{r['residual_findings']} findings left after applying the plan")
    for k in ("noisy_not_clustered", "slo_met_after", "capacity_changes_minimal",
              "oversized_change_blocked", "apply_requires_approval", "ungrounded_text_rejected"):
        if not r[k]:
            bad.append(f"{k} is false")
    return bad


def markdown(r: dict) -> str:
    return "\n".join([
        "# Eval report (offline, deterministic)", "",
        "| check | result | floor |", "|---|---|---|",
        f"| planted problems found (recall) | {r['finding_recall']:.0%} | 100% |",
        f"| findings that are planted problems (precision) | {r['finding_precision']:.0%} | 100% |",
        f"| always-flaky tests left out of every cluster | {r['noisy_not_clustered']} | true |",
        f"| every pool meets its wait SLO after the plan | {r['slo_met_after']} | true |",
        f"| capacity changes are the smallest that work | {r['capacity_changes_minimal']} | true |",
        f"| findings left after applying the plan | {r['residual_findings']} | 0 |",
        f"| failed sessions in replayed history | {r['failures_before']} to "
        f"{r['failures_after']} ({r['failure_drop']:.0%} fewer) | 60% fewer |",
        f"| oversized change blocked by gate | {r['oversized_change_blocked']} | true |",
        f"| apply refused without approval | {r['apply_requires_approval']} | true |",
        f"| ungrounded model text rejected | {r['ungrounded_text_rejected']} | true |", ""])


if __name__ == "__main__":
    res = run()
    out = markdown(res)
    print(out)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(out)
    problems = check(res)
    if problems:
        print("GATE FAILED:", "; ".join(problems))
        sys.exit(1)
    print("gate: pass")
