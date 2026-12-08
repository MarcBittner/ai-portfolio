"""Compliance evidence pack: every framework requirement a rule supports becomes a control with a pass/fail result computed from the live state, the resources it covered and a content hash so a later run can show the evidence did not change."""

from __future__ import annotations

import hashlib
import json

from .aws import State
from .rules import RULES, evaluate


def pack(state: State) -> dict:
    findings = evaluate(state)
    by_rule: dict[str, list[dict]] = {}
    for f in findings:
        by_rule.setdefault(f["rule"], []).append(f)
    controls: dict[str, dict] = {}
    for rule in RULES.values():
        for c in rule.controls:
            row = controls.setdefault(c, {"control": c, "framework": c.rsplit(" ", 1)[0], "rules": [], "failing": []})
            row["rules"].append(rule.id)
            row["failing"] += [f["id"] for f in by_rule.get(rule.id, [])]
    out = []
    for c in sorted(controls.values(), key=lambda r: r["control"]):
        c["status"] = "fail" if c["failing"] else "pass"
        c["failing"] = sorted(set(c["failing"]))
        c["hash"] = hashlib.sha256(json.dumps({k: c[k] for k in ("control", "rules", "failing", "status")}, sort_keys=True).encode()).hexdigest()[:12]
        out.append(c)
    frameworks: dict[str, dict] = {}
    for c in out:
        fw = frameworks.setdefault(c["framework"], {"pass": 0, "fail": 0})
        fw[c["status"]] += 1
    return {"controls": out, "frameworks": dict(sorted(frameworks.items())), "pack_hash": hashlib.sha256("".join(c["hash"] for c in out).encode()).hexdigest()[:16]}
