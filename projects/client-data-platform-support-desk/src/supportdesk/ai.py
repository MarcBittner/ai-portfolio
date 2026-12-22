"""The model words the client update; code checks it and falls back to a plain template."""
from __future__ import annotations

import json
import os
import re
import urllib.request

JARGON = ("bronze", "silver", "gold layer", "watermark", "merge", "sql", "dimension", "fact table", "column", "schema")
DONE = re.compile(r"\b(resolved|fixed|corrected|restored)\b", re.IGNORECASE)


def template(t: dict, fixed: bool, total: str) -> str:
    if fixed:
        return (f"{t['id']}: the {t['report']} is fixed. We reloaded it and it now matches your source system "
                f"at {total}. We have added the cause to your runbook so it is caught earlier next time.")
    return (f"{t['id']}: we are working on the {t['report']}. Please do not rely on today's figures yet. "
            f"We will update you again within the hour.")


def problems(text: str, t: dict, fixed: bool) -> list[str]:
    found = []
    low = text.lower()
    if t["id"].lower() not in low:
        found.append("no ticket number")
    if t["report"].split()[-1].lower() not in low:
        found.append("does not name the report")
    if any(re.search(rf"\b{re.escape(w)}\b", low) for w in JARGON):
        found.append("technical jargon")
    # A model can attach a correct figure to the wrong thing, so only code states figures.
    if re.search(r"\d", low.replace(t["id"].lower(), "")):
        found.append("quotes a figure")
    if not fixed and DONE.search(text):
        found.append("claims a fix that has not happened")
    if not 80 <= len(text) <= 900:
        found.append("wrong length")
    return found


def client_update(t: dict, fixed: bool, total: str) -> dict:
    fallback = template(t, fixed, total)
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"text": fallback, "label": "Plain template (no model configured)"}
    state = "It is now fixed." if fixed else "It is NOT fixed yet."
    prompt = (f"Ticket {t['id']}. Report: {t['report']}. The client said: {t['said']} {state} "
              "Write a status update to the client of two or three full sentences. Start with the ticket number, "
              "name the report, and say what this means for their next meeting or decision. "
              "Speak to the client as you. Business words only, no figures, no technical terms, no greeting, no sign-off.")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "user", "content": prompt}], "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": "support-desk"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"].strip().replace("**", "")
    except (OSError, KeyError, ValueError, IndexError):
        return {"text": fallback, "label": "Plain template (model unreachable)"}
    bad = problems(text, t, fixed)
    if bad:
        return {"text": fallback, "label": f"Plain template (model draft rejected: {', '.join(bad)})"}
    if fixed:
        text += f" The report total is now {total} and matches your source system."
    return {"text": text, "label": "Written by a language model, checked by code"}
