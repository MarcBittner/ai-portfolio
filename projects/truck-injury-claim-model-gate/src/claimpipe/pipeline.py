"""The gates. Every pass or fail is decided here; no model output can change one."""

from __future__ import annotations

import hashlib
import json
import math

from .notes import FIELDS, NOTES, VERSIONS
from .releases import RELEASES

MAX_DROP = 0.02
RECALL_FLOOR = 0.95
MAX_ERROR_DELTA = 0.01
MAX_P95_RATIO = 1.25
BASE_ERROR, BASE_P95 = 0.008, 900
STEPS = (5, 25, 100)


def score(version: str) -> dict:
    """Per field: accuracy, and recall on the positive class for flags (a missed red flag is the costly error)."""
    preds = [(VERSIONS[version](n["text"]), n["labels"]) for n in NOTES]
    out = {}
    for f in FIELDS:
        acc = math.fsum(p[f] == y[f] for p, y in preds) / len(preds)
        pos = [p[f] for p, y in preds if y[f] is True]
        out[f] = {"accuracy": round(acc, 3), "recall": round(sum(pos) / len(pos), 3) if pos else None}
    return out


def eval_gate(version: str, baseline: str) -> dict:
    cand, base = score(version), score(baseline)
    fails = []
    for f in FIELDS:
        if base[f]["accuracy"] - cand[f]["accuracy"] > MAX_DROP:
            fails.append(f"{f}: accuracy {base[f]['accuracy']:.1%} to {cand[f]['accuracy']:.1%}")
        r = cand[f]["recall"]
        if r is not None and r < RECALL_FLOOR:
            fails.append(f"{f}: recall {r:.1%} is below the {RECALL_FLOOR:.0%} floor")
    missed = [n["id"] for n in NOTES if any(n["labels"][f] is True and not VERSIONS[version](n["text"])[f] for f in FIELDS)]
    return {"name": "eval", "passed": not fails, "findings": fails, "table": {"candidate": cand, "baseline": base}, "missed": missed[:6], "notes": len(NOTES)}


def scan_plan(plan: dict) -> list[str]:
    found = []
    for rc in plan.get("resource_changes", []):
        after = rc["change"].get("after") or {}
        policy = after.get("policy")
        if isinstance(policy, str):
            policy = json.loads(policy)
        for st in (policy or {}).get("Statement", []):
            if st.get("Effect") != "Allow":
                continue
            actions = st["Action"] if isinstance(st["Action"], list) else [st["Action"]]
            resources = st["Resource"] if isinstance(st["Resource"], list) else [st["Resource"]]
            found += [f"{rc['address']}: wildcard action {a}" for a in actions if a.endswith("*")]
            if "*" in resources:
                found.append(f"{rc['address']}: Resource is *")
        if after.get("type") == "ingress" and "0.0.0.0/0" in after.get("cidr_blocks", []):
            found.append(f"{rc['address']}: port {after.get('from_port')} open to 0.0.0.0/0")
    return found


def scan_gate(plan: dict) -> dict:
    found = scan_plan(plan)
    return {"name": "iam-scan", "passed": not found, "findings": found}


def canary_gate(observed: dict) -> dict:
    steps, rolled = [], None
    for pct in STEPS:
        err, p95 = observed[pct]
        why = []
        if err - BASE_ERROR > MAX_ERROR_DELTA:
            why.append(f"error rate {err:.1%} against {BASE_ERROR:.1%}")
        if p95 / BASE_P95 > MAX_P95_RATIO:
            why.append(f"p95 {p95} ms against {BASE_P95} ms")
        steps.append({"traffic": pct, "error_rate": err, "p95_ms": p95, "passed": not why})
        if why:
            rolled = f"at {pct}% traffic: " + "; ".join(why)
            break
    return {"name": "canary", "passed": rolled is None, "findings": [f"rolled back {rolled}"] if rolled else [], "steps": steps}


def run(release_id: str) -> dict:
    """Stages run in order and the first failure stops the line, as a CI pipeline would."""
    rel = RELEASES[release_id]
    stages = []
    for gate in (lambda: scan_gate(rel["plan"]), lambda: eval_gate(rel["version"], rel["baseline"]), lambda: canary_gate(rel["canary"])):
        stages.append(gate())
        if not stages[-1]["passed"]:
            break
    failed = next((s["name"] for s in stages if not s["passed"]), None)
    status = "awaiting-approval" if not failed else ("rolled-back" if failed == "canary" else "blocked")
    return {"id": release_id, "title": rel["title"], "author": rel["author"], "diff": rel["diff"], "status": status,
            "failed_stage": failed, "stages": stages}


class Ledger:
    """Append-only, hash-chained change records."""

    def __init__(self) -> None:
        self.entries: list[dict] = []

    def add(self, event: dict) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        digest = hashlib.sha256((prev + json.dumps(event, sort_keys=True)).encode()).hexdigest()
        self.entries.append({"event": event, "prev": prev, "hash": digest})
        # Public demo: bounded memory. The chain is then verified from the oldest record kept.
        del self.entries[:-200]
        return self.entries[-1]

    def verify(self) -> bool:
        prev = self.entries[0]["prev"] if self.entries else ""
        for e in self.entries:
            if e["prev"] != prev or hashlib.sha256((prev + json.dumps(e["event"], sort_keys=True)).encode()).hexdigest() != e["hash"]:
                return False
            prev = e["hash"]
        return True

    def approve(self, result: dict, approver: str) -> tuple[bool, str]:
        approver = approver.strip().lower()
        if result["status"] != "awaiting-approval":
            ok, why = False, f"release is {result['status']}: a failed gate cannot be approved"
        elif not approver:
            ok, why = False, "an approver name is required"
        elif approver == result["author"]:
            ok, why = False, f"{approver} wrote this change and cannot approve it"
        else:
            ok, why = True, f"promoted: approved by {approver}"
        self.add({"release": result["id"], "approver": approver, "accepted": ok, "reason": why})
        return ok, why
