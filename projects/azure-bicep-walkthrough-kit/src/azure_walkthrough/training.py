"""Demonstration records for AI training, and a grader that scores an answer against a record's checks."""

from __future__ import annotations

import json
import re
from typing import Any

from .bicep import Template
from .ops import diagnose_blob_403, diagnose_ssh
from .review import review
from .walkthrough import build

GENERIC = {"enabled", "disabled", "standard", "none", "on", "off", "", "basics"}


def _checks(values: Any) -> list[str]:
    out: list[str] = []
    for v in values:
        m = re.search(r"\(([A-Z]{2,4})\)", v)
        v = m.group(1) if m else v
        if v.lower() not in GENERIC and v not in out:
            out.append(v)
    return out


def records(tpl: Template, source: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for w in build(tpl):
        out.append({"id": w["id"], "kind": "provision", "task": f"In the Azure Portal, {w['title'][0].lower()}{w['title'][1:]}.",
                    "reference_steps": [f"{s['blade']} > {s['tab']}: set {s['field']} to {s['value']}" for s in w["steps"]],
                    "expected_state": w["verify"], "checks": _checks(s["value"] for s in w["steps"]),
                    "source_line": w["line"]})
    for f in review(tpl):
        out.append({"id": f["id"], "kind": "review", "task": f"Review the template for the {f['pillar']} issue on {f['resource']} and say how to fix it in the Portal.",
                    "reference_steps": f["portal"], "expected_state": f["fix"],
                    "checks": [f["portal"][-1].split(": ")[-1], f["portal"][1]], "source_line": f["line"]})
    for d in (diagnose_ssh(tpl), diagnose_blob_403(tpl)):
        out.append({"id": d["id"], "kind": "troubleshoot", "task": d["title"] + ". Find the cause and the fix.",
                    "reference_steps": d["checks"], "expected_state": d["fix"],
                    "checks": [d["cause"].split(" ")[0]] + re.findall(r"\b[A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)+\b|\b\d{2,}\b", d["cause"])[:2],
                    "source_line": 0})
    for r in out:
        r["source"] = source
    return out


def jsonl(recs: list[dict[str, Any]]) -> str:
    return "\n".join(json.dumps(r, sort_keys=True) for r in recs) + "\n"


def grade(rec: dict[str, Any], answer: str) -> dict[str, Any]:
    low = answer.lower()
    hit = [c for c in rec["checks"] if c.lower() in low]
    miss = [c for c in rec["checks"] if c.lower() not in low]
    score = round(len(hit) / len(rec["checks"]), 2) if rec["checks"] else 0.0
    return {"id": rec["id"], "score": score, "found": hit, "missing": miss,
            "feedback": ("Complete: every expected value is present." if not miss else
                         "Missing: " + "; ".join(miss) + ". An AI-training reviewer would mark this answer incomplete.")}
