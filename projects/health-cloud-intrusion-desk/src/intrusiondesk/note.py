"""The model writes the update to engineering and compliance; code decides whether it can be shown."""

import re

from . import gateway

SYSTEM = (
    "You write a short security incident update for engineering and compliance. Use only the facts given. "
    "Three sentences, plain English. Cite event ids like [E05] after each claim. Do not say the incident is contained or resolved."
)


def facts(inc: dict) -> str:
    lines = [f"{e['id']} {e['time']} {e['actor']} {e['action']}: {'; '.join(e['alerts']) or 'no alert'}" for e in inc["timeline"]]
    return f"Severity {inc['severity']}. Patient data involved: {inc['patient_data']}.\n" + "\n".join(lines)


def template(inc: dict) -> str:
    ids = {e["action"]: e["id"] for e in inc["timeline"]}
    return (
        f"{inc['severity']}: a staff sign-on for {inc['person']} was used from an unfamiliar network [{ids['AssumeRoleWithSAML']}]. "
        f"A new access key was created and audit logging was stopped [{ids['CreateAccessKey']}] [{ids['StopLogging']}]. "
        f"A snapshot of the session notes database was shared with an outside account, so treat patient data as exposed until shown otherwise [{ids['ModifyDBSnapshotAttribute']}]."
    )


def check(text: str, inc: dict) -> list[str]:
    known = {e["id"] for e in inc["timeline"]}
    cited = set(re.findall(r"\bE\d{2}\b", text))
    problems = []
    if not cited:
        problems.append("cites no evidence")
    if cited - known:
        problems.append("cites events that are not in this incident: " + ", ".join(sorted(cited - known)))
    if re.search(r"\b(contained|resolved|remediated|no (patient )?data (was )?(accessed|exposed|affected))\b", text, re.I):
        problems.append("claims an outcome the evidence does not show")
    return problems


BAD_DRAFT = "The alert on [E99] was a false positive. The incident is contained and no patient data was exposed."


def draft(inc: dict, simulate_bad: bool = False, visitor: str = "") -> dict:
    bad = {"text": BAD_DRAFT, "tier": "simulated", "label": "deliberately wrong draft"}
    reply = bad if simulate_bad else gateway.chat(SYSTEM, facts(inc), max_tokens=130, visitor=visitor)
    if not reply or not reply["text"].strip():
        return {"text": template(inc), "written_by": "rules (no model answered)", "rejected": None}
    problems = check(reply["text"], inc)
    if problems:
        return {"text": template(inc), "written_by": "rules (model draft rejected)", "rejected": {"draft": reply["text"], "reasons": problems}}
    return {"text": reply["text"].strip(), "written_by": f"model: {reply['label']} ({reply['tier']} tier)", "rejected": None}
