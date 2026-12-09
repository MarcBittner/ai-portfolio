"""The model drafts the query and words the alert note. Its output is checked before anyone relies on it."""

import re

from huntverify import hunts, model, telemetry

SYSTEM = ("You write one SQLite SELECT that hunts for the activity in a threat note. Reply with SQL only. "
          "Start with: SELECT event_id, ts, host FROM <table>. Copy strings exactly from the note and match them with LIKE '%text%'. "
          "Combine alternative signs with OR. Use parentheses.")


def extract_sql(text: str) -> str:
    fenced = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    body = fenced.group(1) if fenced else text
    start = re.search(r"\b(SELECT|WITH)\b", body, re.I)
    return body[start.start():].split(";")[0].strip() if start else body.strip()[:600]


def draft(hunt_id: str, visitor: str = "", failed: str = "", previous: str = "") -> dict:
    hunt = hunts.HUNTS[hunt_id]
    prompt = f"Table: {telemetry.schema_text([hunt['table']])}\nThreat note: {hunt['intel']}"
    if previous:
        prompt += f"\nYour last query was rejected.\nQuery: {previous[:600]}\nProblems: {failed[:400]}\nWrite a corrected query."
    reply = model.chat(SYSTEM, prompt, 160, visitor)
    if not reply or reply.get("error"):
        why = reply["error"] if reply else "no gateway configured"
        return {"sql": hunt["sql"], "source": "reference", "tier": "none", "model": "", "note": f"No model answer ({why}). This is the reviewed reference query."}
    return {"sql": extract_sql(reply["text"]), "source": "model", "tier": reply["tier"], "model": reply["model"], "note": reply.get("label", "")}


def facts_text(facts: dict) -> str:
    return f"host {facts['host']}, hunt {facts['title']}, matched at {facts['ts']}, {facts['events']} events within 30 minutes from sources: {', '.join(facts['sources'])}"


def invented_values(text: str, facts: str) -> list[str]:
    return sorted(set(re.findall(r"mac-\d+|\d+(?:[.:]\d+)*", text)) - set(re.findall(r"mac-\d+|\d+(?:[.:]\d+)*", facts)))


def note(facts: dict, visitor: str = "") -> dict:
    base = facts_text(facts)
    template = f"{facts['title']} matched on {facts['host']} at {facts['ts']}. Review the {facts['events']} surrounding events before isolating the device."
    reply = model.chat("Write two short sentences for an on-call responder. Use only the facts given. No new numbers or names.", base, 90, visitor)
    if not reply or reply.get("error"):
        return {"text": template, "tier": "none", "model": "", "rejected": ""}
    bad = invented_values(reply["text"], base)
    if bad:
        return {"text": template, "tier": reply["tier"], "model": reply["model"], "rejected": "model text used values not in the facts: " + ", ".join(bad)}
    return {"text": reply["text"], "tier": reply["tier"], "model": reply["model"], "rejected": ""}
