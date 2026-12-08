"""Offline eval: planner output against a hand-labelled answer key. No model involved."""

from __future__ import annotations

import sys
from pathlib import Path

from clusterplan.adr import grounded
from clusterplan.detect import detect
from clusterplan.model import recommend
from clusterplan.planner import Session

KEY_FINDINGS = {"api-saturation", "etcd-pressure", "crd-conflict", "isolation-breach",
                "gpu-overcommit"}
KEY_MODELS = {
    "atlas-training": "kamaji", "beacon-inference": "vcluster", "cobalt-health": "kamaji",
    "delta-ci": "vcluster", "ember-research": "vcluster", "flux-batch": "vcluster",
    "grove-saas": "shared", "harbor-internal": "shared",
}
KEY_CHANGE_TARGETS = {"delta-ci", "ember-research", "cobalt-health", "flux-batch"}
FLOORS = {"finding_recall": 1.0, "finding_precision": 1.0, "model_accuracy": 0.85,
          "residual_findings": 0}


def run() -> dict:
    s = Session()
    found = {f["id"] for f in s.analyze()}
    tp = len(found & KEY_FINDINGS)
    recs = {t.name: recommend(t) for t in s.tenants}
    wrong = {n: (recs[n], k) for n, k in KEY_MODELS.items() if recs[n] != k}
    moved = {op["tenant"] for c in s.changes.values() for op in c.ops}
    for c in s.changes.values():
        s.approve(c.id)
        s.apply(c.id)
    residual = detect(s.tenants)
    s2 = Session()
    s2.analyze()
    big = s2.propose([t.name for t in s2.tenants], "kamaji")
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
    bad_text = "Move atlas-prod to kamaji to save 4242 qps."
    guard_rejects, _ = grounded(bad_text, "atlas-training 700 qps", s.tenants)
    return {
        "finding_recall": round(tp / len(KEY_FINDINGS), 3),
        "finding_precision": round(tp / len(found), 3),
        "model_accuracy": round(1 - len(wrong) / len(KEY_MODELS), 3),
        "model_misses": wrong,
        "changes_touch_key_tenants": moved <= KEY_CHANGE_TARGETS,
        "residual_findings": len(residual),
        "oversized_change_blocked": gate_blocks and approve_blocked,
        "apply_requires_approval": apply_needs_approval,
        "ungrounded_text_rejected": not guard_rejects,
    }


def check(r: dict) -> list[str]:
    bad = []
    for k in ("finding_recall", "finding_precision", "model_accuracy"):
        if r[k] < FLOORS[k]:
            bad.append(f"{k} {r[k]} < {FLOORS[k]}")
    if r["residual_findings"] > FLOORS["residual_findings"]:
        bad.append(f"{r['residual_findings']} findings left after applying the plan")
    for k in ("oversized_change_blocked", "apply_requires_approval",
              "ungrounded_text_rejected", "changes_touch_key_tenants"):
        if not r[k]:
            bad.append(f"{k} is false")
    return bad


def markdown(r: dict) -> str:
    miss = "; ".join(f"{n}: planner {a}, key {b}" for n, (a, b) in r["model_misses"].items())
    return "\n".join([
        "# Eval report (offline, deterministic)", "",
        "| check | result | floor |", "|---|---|---|",
        f"| problems found vs key (recall) | {r['finding_recall']:.0%} | 100% |",
        f"| problems found vs key (precision) | {r['finding_precision']:.0%} | 100% |",
        f"| tenant model vs labelled key | {r['model_accuracy']:.1%} | 85% |",
        f"| findings left after applying the plan | {r['residual_findings']} | 0 |",
        f"| oversized change blocked by gate | {r['oversized_change_blocked']} | true |",
        f"| apply refused without approval | {r['apply_requires_approval']} | true |",
        f"| ungrounded model text rejected | {r['ungrounded_text_rejected']} | true |",
        "", f"Known disagreement with the key: {miss or 'none'}.", ""])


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
