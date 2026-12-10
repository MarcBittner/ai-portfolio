"""The model may propose a fix and write the pull request note. Code checks both."""

from __future__ import annotations

import json
import re

from . import llm
from .rules import APP_SG, draft_fix, review, verify

NOTE_SYSTEM = "You write pull request notes for infrastructure changes. Reply with two short plain sentences: the main risk to patient data, then what the fix changes. Use only the facts given."
FIX_SYSTEM = "You fix Terraform security problems. Reply with the completed JSON only, no prose. Keys are the resource names given. Values are the attributes to change."
HINTS = {
    "DB-PUBLIC": '"publicly_accessible": false',
    "NET-5432": f'"cidr_blocks": null, "source_security_group_id": "{APP_SG}"',
    "DB-ENCRYPT": '"storage_encrypted": true',
    "DB-BACKUP": '"backup_retention_period": 14',
    "DB-PROTECT": '"deletion_protection": true',
    "DB-TLS": '"parameter": [{"name": "rds.force_ssl", "value": "1"}]',
}


def parse_json(text: str) -> object:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except ValueError:
        return None


def propose(plan: dict, visitor: str = "") -> dict:
    findings = [f for f in review(plan)["findings"] if f["fixable"]]
    if not findings:
        return {"accepted": False, "problems": ["There is nothing here a code edit can fix."], "source": "no model call"}
    facts = "\n".join(f"{f['address']} has this problem: {f['title']}. The safe setting is {HINTS[f['rule']]}" for f in findings)
    facts += "\nComplete this JSON: {" + ", ".join(f'"{a}": {{...}}' for a in dict.fromkeys(f["address"] for f in findings)) + "}"
    try:
        a = llm.chat(FIX_SYSTEM, facts, visitor=visitor, max_tokens=160, timeout=110)
    except llm.LLMUnavailable as exc:
        return {"accepted": False, "problems": [f"Model unavailable: {exc}. The drafted fix from code still works."], "source": "no model answer"}
    edits = parse_json(a.text)
    result = verify(plan, edits)
    return {**result, "edits": edits, "raw": a.text, "source": f"proposed by {a.label} ({a.tier} tier), checked by code"}


def template(plan: dict) -> str:
    findings = review(plan)["findings"]
    if not findings:
        return "No risk to the database was found in this plan."
    top = next((f for f in findings if f["rule"] in ("DB-PUBLIC", "NET-5432")), findings[0])
    fixed = len(draft_fix(plan))
    return f"Main risk: {top['title'].lower()} on {top['address']}. {top['why']} The drafted fix edits {fixed} resource{'s' if fixed != 1 else ''}."


def note_problem(text: str, plan: dict) -> str:
    known = {rc["address"] for rc in plan["resource_changes"]}
    for ref in re.findall(r"\baws_[a-z0-9_]+\.[a-z0-9_]+", text):
        if ref not in known and ref not in APP_SG:
            return f"it named {ref}, which is not in the plan"
    if review(plan)["findings"] and re.search(r"\b(safe to (apply|merge|deploy)|no risk|low[- ]risk|HIPAA[- ]compliant)\b", text, re.I):
        return "it called a blocked change safe"
    return ""


def note(plan: dict, visitor: str = "") -> dict:
    facts = "\n".join(f"- {f['address']}: {f['title']}. {f['why']}" for f in review(plan)["findings"][:3])
    if not facts:
        return {"text": template(plan), "source": "written by code"}
    facts += f"\nThe fix sets: {json.dumps(draft_fix(plan))}"
    try:
        a = llm.chat(NOTE_SYSTEM, facts, visitor=visitor, max_tokens=70, timeout=110)
    except llm.LLMUnavailable as exc:
        return {"text": template(plan), "source": f"written by code (model unavailable: {exc})"}
    text = a.text.strip()
    cut = max(text.rfind(". "), len(text) - 1 if text.endswith(".") else -1)
    text = text[: cut + 1] if cut > 0 else text
    problem = note_problem(text, plan)
    if problem:
        return {"text": template(plan), "source": f"written by code (model note rejected: {problem})"}
    return {"text": text, "source": f"written by {a.label} ({a.tier} tier), checked against the plan"}
