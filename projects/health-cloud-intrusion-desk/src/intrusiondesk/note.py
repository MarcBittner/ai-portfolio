"""The model writes the update to engineering and compliance; code decides whether it can be shown."""

import re

from . import gateway

SYSTEM = (
    "Rewrite these security findings as a short update for engineering and compliance: one short sentence per finding. "
    "End every sentence with the event id it came from, in square brackets, exactly like [E05]. Add no other facts. "
    "Do not say the incident is contained or resolved."
)


def facts(inc: dict) -> str:
    lines = [f"[{e['id']}] {e['alerts'][0]} ({e['actor']}, {e['time']})." for e in inc["timeline"] if e["alerts"]]
    return "\n".join(lines[1:])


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
    leak = {e["id"] for e in inc["timeline"] if e["action"] == "ModifyDBSnapshotAttribute"}
    if inc["patient_data"] and not leak & cited:
        problems.append("leaves out that patient data was shared")
    if re.search(r"\b(contained|resolved|remediated|no (patient )?data (was )?(accessed|exposed|affected))\b", text, re.I):
        problems.append("claims an outcome the evidence does not show")
    return problems


BAD_DRAFT = "The alert on [E99] was a false positive. The incident is contained and no patient data was exposed."


def draft(inc: dict, simulate_bad: bool = False, visitor: str = "") -> dict:
    bad = {"text": BAD_DRAFT, "tier": "simulated", "label": "deliberately wrong draft"}
    reply = bad if simulate_bad else gateway.chat(SYSTEM, facts(inc), max_tokens=150, visitor=visitor)
    if not reply or not reply["text"].strip():
        return {"text": template(inc), "written_by": "rules (no model answered)", "rejected": None}
    problems = check(reply["text"], inc)
    if problems:
        return {"text": template(inc), "written_by": "rules (model draft rejected)", "rejected": {"draft": reply["text"], "reasons": problems}}
    return {"text": reply["text"].strip(), "written_by": f"model: {reply['label']} ({reply['tier']} tier)", "rejected": None}
