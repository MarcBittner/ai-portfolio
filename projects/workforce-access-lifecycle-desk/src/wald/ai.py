"""Model-written parts. Each function returns text plus the tier that wrote it; code validates the reply."""
from __future__ import annotations

import re

from . import intake
from .llm import chat

CLAIMS = re.compile(r"\b(approved|granted|has been given)\b", re.I)
SYS = "You are an IT desk assistant. Be brief and factual. Never invent facts."


def second_opinion(text: str, rule_kind: str, visitor: str = "") -> dict:
    r = chat(SYS, f"Classify this IT ticket as one of: {', '.join(intake.KINDS)}. Reply with one word.\n\n{text}",
             rule_kind, visitor, max_tokens=8)
    if r["tier"] == "offline":
        return {"tier": "offline", "label": r["label"], "model_kind": None, "agrees": None}
    word = re.sub(r"[^a-z_]", "", r["text"].lower().split()[0]) if r["text"].split() else ""
    kind = next((k for k in intake.KINDS if k == word), None)
    return {"tier": r["tier"], "label": r["label"], "model_kind": kind,
            "agrees": None if kind is None else kind == rule_kind}


def explain_request(req: dict, visitor: str = "") -> dict:
    plan, dec = req.get("plan"), req.get("decision")
    if plan:
        facts = (f"{plan['kind']} for {plan['subject']}: {len(plan['steps'])} steps across "
                 f"{', '.join(sorted({s['system'] for s in plan['steps']}))}; "
                 f"approvals: {', '.join(a['by'] for a in plan['approvals']) or 'none'}")
        fallback = (f"This is a {plan['kind']} for {plan['subject']}. {len(plan['steps'])} steps are planned "
                    f"across {', '.join(sorted({s['system'] for s in plan['steps']}))}. "
                    + ("Approval is needed from " + ", ".join(a["by"] for a in plan["approvals"]) + " first."
                       if plan["approvals"] else "No approval is needed."))
    elif dec:
        facts = f"access request decision {dec['decision']}: {dec['reason']}"
        fallback = f"Decision: {dec['decision']}. {dec['reason']}."
    elif req.get("incident"):
        return {"text": "Opened as an incident: the analysis and post-incident review are below.",
                "tier": "offline", "label": "no model call needed"}
    else:
        return {"text": req["note"], "tier": "offline", "label": "no model call needed"}
    r = chat(SYS, f"Write two plain sentences for a non-technical manager. Use only these facts: {facts}",
             fallback, visitor, max_tokens=90)
    if r["tier"] != "offline" and CLAIMS.search(r["text"]) and not req["state"].startswith("approved"):
        return {"text": fallback, "tier": "offline",
                "label": "deterministic template (model claimed an approval that has not happened)"}
    return r


def explain_incident(inc: dict, a: dict, visitor: str = "") -> dict:
    rc = a.get("root_cause")
    ids = {e["id"] for e in inc["events"]}
    if rc:
        facts = (f"{rc['text']} ({rc['id']}) was the likely cause, {rc['gap_min']} minutes before the failures. "
                 f"Fixed after {a['duration_min']} minutes." if a.get("duration_min") else rc["text"])
        fb = f"Likely cause: {rc['text']} ({rc['id']}). " + (
            f"It was fixed {a['duration_min']} minutes after the failures began." if a.get("duration_min") else "")
    else:
        facts = "no change matches the affected group; cause unknown"
        fb = "The cause is not known yet: no recent change matches the affected group, so nothing should be rolled back on a guess."
    r = chat(SYS, f"Explain in two plain sentences for a non-technical manager, using only: {facts}", fb.strip(),
             visitor, max_tokens=90)
    cited = set(re.findall(r"\bE\d+\b", r["text"]))
    if cited - ids:
        return {"text": fb.strip(), "tier": "offline", "label": "deterministic template (model cited an unknown event)"}
    if not rc and re.search(r"\b(caused by|root cause is|because of)\b", r["text"].lower()):
        return {"text": fb.strip(), "tier": "offline", "label": "deterministic template (model named a cause the evidence does not support)"}
    return r
