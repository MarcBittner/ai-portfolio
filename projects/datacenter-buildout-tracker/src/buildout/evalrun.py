"""Offline eval: tracker output against a hand-labelled answer key. No model involved."""

from __future__ import annotations

import sys
from pathlib import Path

from buildout import feed
from buildout.brief import grounded
from buildout.data import PO
from buildout.planner import Session

KEY_FINDINGS = {"schedule-slip", "power-n1", "oversubscription", "single-carrier",
                "stuck-burnin"}
KEY_FIXES = {
    "schedule-slip": {("resource", "PO-2203")},
    "power-n1": {("defer", "sin1-r05")},
    "oversubscription": {("uplinks", "iad2-r03")},
    "single-carrier": {("carrier", "sin1")},
    "stuck-burnin": {("rma", "iad2-r04-h03"), ("rma", "iad2-r04-h07"),
                     ("rma", "iad2-r04-h11")},
}
FLOORS = {"finding_recall": 1.0, "finding_precision": 1.0, "fix_match": 1.0,
          "feed_label_accuracy": 0.85, "residual_findings": 0}


def op_key(op: dict) -> tuple[str, str]:
    return op["kind"], op.get("po") or op.get("host") or op.get("rack") or op["site"]


def run() -> dict:
    s = Session()
    found = {f["id"] for f in s.analyze()}
    tp = len(found & KEY_FINDINGS)
    fixes: dict[str, set] = {}
    for c in s.changes.values():
        for rid in c.resolves:
            fixes.setdefault(rid, set()).update(op_key(o) for o in c.ops)
    fix_ok = sum(1 for k, v in KEY_FIXES.items() if fixes.get(k) == v)
    for c in list(s.changes.values()):
        s.approve(c.id)
        s.apply(c.id)
    residual = s.state.findings()
    s2 = Session()
    s2.analyze()
    open_ids = [p.id for p in s2.state.pos if not p.delivered]
    big = s2.propose(open_ids)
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
    guard_rejects, _ = grounded("fra1 is late by 99 days; move sea1.", "fra1 6 days",
                                ["fra1", "sin1", "iad2"])
    wrong = {m.id: (feed.classify_rules(m.text), m.key) for m in feed.FEED
             if feed.classify_rules(m.text) != m.key}
    pos: list[PO] = Session().state.pos
    return {
        "finding_recall": round(tp / len(KEY_FINDINGS), 3),
        "finding_precision": round(tp / len(found), 3),
        "fix_match": round(fix_ok / len(KEY_FIXES), 3),
        "feed_label_accuracy": round(1 - len(wrong) / len(feed.FEED), 3),
        "feed_misses": wrong,
        "residual_findings": len(residual),
        "oversized_change_blocked": (not big.blast["ok"]) and approve_blocked,
        "apply_requires_approval": apply_needs_approval,
        "ungrounded_text_rejected": not guard_rejects,
        "po_count": len(pos),
    }


def check(r: dict) -> list[str]:
    bad = []
    for k in ("finding_recall", "finding_precision", "fix_match", "feed_label_accuracy"):
        if r[k] < FLOORS[k]:
            bad.append(f"{k} {r[k]} < {FLOORS[k]}")
    if r["residual_findings"] > FLOORS["residual_findings"]:
        bad.append(f"{r['residual_findings']} findings left after applying the plan")
    for k in ("oversized_change_blocked", "apply_requires_approval", "ungrounded_text_rejected"):
        if not r[k]:
            bad.append(f"{k} is false")
    return bad


def markdown(r: dict) -> str:
    miss = "; ".join(f"message {i}: rules say {a}, key says {b}"
                     for i, (a, b) in r["feed_misses"].items())
    return "\n".join([
        "# Eval report (offline, deterministic)", "",
        "| check | result | floor |", "|---|---|---|",
        f"| problems found vs key (recall) | {r['finding_recall']:.0%} | 100% |",
        f"| problems found vs key (precision) | {r['finding_precision']:.0%} | 100% |",
        f"| proposed fix matches the key | {r['fix_match']:.0%} | 100% |",
        f"| feed messages labelled like the key (rules) | {r['feed_label_accuracy']:.1%} | 85% |",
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
