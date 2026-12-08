"""Review and simulated apply of one change document."""

from __future__ import annotations

import difflib
import hashlib
import json

from .checks import check, wave_traffic
from .fixes import apply_fix, fix_all, verify_each
from .model import CLOUDS, Doc, changed_cells, desired_state, dump, ops, parse, vcpus, wave_list


class Blocked(Exception):
    def __init__(self, message: str, findings: list[str]):
        super().__init__(message)
        self.findings = findings


class ApprovalRequired(Exception):
    pass


def _udiff(before: str, after: str) -> list[str]:
    return [ln.rstrip("\n") for ln in difflib.unified_diff(before.splitlines(True), after.splitlines(True), "current", "proposed", n=1)][2:]


def _waves(doc: Doc) -> list[dict]:
    cap = doc.policy["max_wave_traffic"]
    return [{"n": i + 1, "cells": w, "traffic": wave_traffic(doc, w), "over_cap": wave_traffic(doc, w) > cap} for i, w in enumerate(wave_list(doc))]


def plan_hash(doc: Doc) -> str:
    return hashlib.sha256(json.dumps({"c": doc.changes, "w": wave_list(doc)}, sort_keys=True).encode()).hexdigest()[:16]


def _fix_diff(doc: Doc, finding: dict, fixed: Doc) -> list[str]:
    if finding["code"] in {"DR_PAIR_COLLISION", "BLAST_RADIUS"}:
        return _udiff(dump({"waves": wave_list(doc)}), dump({"waves": wave_list(fixed)}))
    cid = finding["cells"][0]
    return _udiff(dump({cid: doc.changes.get(cid, {})}), dump({cid: fixed.changes.get(cid, {})}))


def review(text: str) -> dict:
    doc = parse(text)
    findings = check(doc)
    checked = verify_each(doc, findings)
    for f, v in zip(findings, checked, strict=True):
        fixed, _ = apply_fix(doc, f)
        f["fix"] = {**v, "diff": _fix_diff(doc, f, fixed)}
    proposed = fix_all(doc, findings) if findings else doc
    left = check(proposed)
    cells = []
    for cid in changed_cells(doc):
        c = doc.cells[cid]
        cells.append({"id": cid, "cloud": c["cloud"], "service": CLOUDS[c["cloud"]], "region": c["region"], "tier": c["tier"], "traffic": c["traffic"],
                      "dr_pair": c["dr_pair"], "ops": ops(c, doc.changes.get(cid, {})),
                      "vcpu": {"live": vcpus(c["live"]), "desired": vcpus(desired_state(c, doc.changes.get(cid, {}))), "quota": c["quota_vcpu"]}})
    return {"title": doc.title, "policy": doc.policy, "cells": cells, "fleet_cells": len(doc.cells),
            "requested": {"waves": _waves(doc), "rollout": "all-at-once" if doc.waves is None else "waves"},
            "findings": findings,
            "proposed": {"waves": _waves(proposed), "hash": plan_hash(proposed), "findings_left": [f["id"] for f in left], "ready": not left,
                         "changes": {k: v for k, v in proposed.changes.items() if v},
                         "diff": _udiff(dump({"changes": {k: v for k, v in doc.changes.items() if v}, "waves": wave_list(doc)}),
                                        dump({"changes": {k: v for k, v in proposed.changes.items() if v}, "waves": wave_list(proposed)}))}}


def _chain(entries: list[dict]) -> list[dict]:
    prev = "0" * 16
    for i, e in enumerate(entries, 1):
        e["seq"], e["prev"] = i, prev
        e["hash"] = hashlib.sha256((prev + json.dumps({k: e[k] for k in ("actor", "action", "target", "outcome")}, sort_keys=True)).encode()).hexdigest()[:16]
        prev = e["hash"]
    return entries


def apply(text: str, target: str, approver: str, plan: str) -> dict:
    rev = review(text)
    if target == "requested" and rev["findings"]:
        raise Blocked(f"BLOCKED: the requested change has {len(rev['findings'])} unresolved finding(s)", [f["id"] for f in rev["findings"]])
    if not rev["proposed"]["ready"]:
        raise Blocked("BLOCKED: no safe plan could be produced", rev["proposed"]["findings_left"])
    if plan != rev["proposed"]["hash"]:
        raise Blocked("BLOCKED: the plan changed since it was reviewed; review it again", [])
    if not approver.strip():
        raise ApprovalRequired("approval required: name the approver before anything is applied")
    who = approver.strip()[:60]
    audit = [{"actor": who, "action": "approve", "target": f"plan {plan}", "outcome": "approved"}]
    for w in rev["proposed"]["waves"]:
        audit.append({"actor": "planner", "action": "wave-start", "target": f"wave {w['n']}: {', '.join(w['cells'])} ({w['traffic']}% of traffic)", "outcome": "started"})
        for cid in w["cells"]:
            n = len(next(c for c in rev["cells"] if c["id"] == cid)["ops"])
            audit.append({"actor": "planner", "action": "apply", "target": cid, "outcome": f"{n} operation(s) applied (simulated)"})
        audit.append({"actor": "planner", "action": "health-gate", "target": f"wave {w['n']}", "outcome": "passed (simulated)"})
    audit.append({"actor": "planner", "action": "complete", "target": rev["title"], "outcome": f"{len(rev['proposed']['waves'])} wave(s) done"})
    return {"applied": True, "simulated": True, "plan": plan, "audit": _chain(audit)}
