"""Drafting. A model may write the update; rules.check decides whether anyone gets to see it."""
import http.client
import json
import os
import urllib.request

from .rules import EXTERNAL, check, hhmm, template
from .seed import CADENCE

SYSTEM = ("You write one incident update. Use only the facts given. Name the affected service exactly. "
          "Never give a cause unless it is marked confirmed. Never say resolved unless the phase is resolved. "
          "Never mention other services, people or vendors. No numbers or times that are not in the facts. "
          "End with 'Next update by HH:MM UTC.' using the time given. Under 70 words, plain text.")


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "user-agent": "incident-update-fact-check"})
    with urllib.request.urlopen(req, timeout=12) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), str(d.get("x_label") or d.get("model") or "language model")


def facts(state: dict, incident_id: str, audience: str, correction: bool) -> str:
    inc = state["incidents"][incident_id]
    cause = inc["cause"]
    known = cause["status"] == "confirmed" or audience not in EXTERNAL
    lines = [f"Audience: {audience}", f"Service: {inc['service']}", f"Region: {inc['region']}",
             f"Phase: {inc['phase']}", f"Started: {hhmm(inc['started'])} UTC",
             f"Peak failing: {inc['peak']:g}%", f"Failing now: {inc['error_now']:g}%",
             f"Cause ({cause['status']}): {cause['text'] if known else 'not confirmed, do not mention it'}",
             f"Data exposure: {inc['data']}",
             f"Next update by: {hhmm(state['now'] + CADENCE[inc['sev']] - 5)} UTC"]
    if inc["in_place"]:
        lines.append(f"In place now: {inc['in_place']}")
    if correction:
        lines.append("Start with 'Correction:'. The last update to this audience is no longer true.")
    return "\n".join(lines)


def draft(state: dict, incident_id: str, audience: str, correction: bool) -> dict:
    note = ""
    if os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = gateway(SYSTEM, facts(state, incident_id, audience, correction))
            # Legal sign-off is a person's step, not something a better draft can fix.
            found = [f for f in check(text, state, incident_id, audience) if f["rule"] != "legal"]
            if not found:
                return {"text": text[:2000], "source": "model", "label": label, "note": ""}
            note = f"The model's draft failed the check ({', '.join(sorted({f['rule'] for f in found}))})."
        except (OSError, http.client.HTTPException, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError):
            note = "The model was unavailable."
    else:
        note = "No model is connected."
    return {"text": template(state, incident_id, audience, correction), "source": "rules", "label": "", "note": note}
