"""The language model is a second reader. Code checks every quote it gives, and it can only lower confidence."""

from __future__ import annotations

import json
import re

from benefits import llm
from benefits.extract import FIELDS, documents

PROMPT_VERSION = "benefits-read-v2"
ASKED = ("status", "copay", "deductible", "visits", "prior_auth")
SYSTEM = (
    "You read insurance documents. Reply with one JSON object only, with keys status, copay, deductible, visits, "
    "prior_auth. Each value is {\"value\": string or null, \"quote\": the exact line it came from}. "
    "status is active or inactive. copay, deductible (remaining) and visits (remaining) are digits only. "
    "prior_auth is required or not required. Use null when the documents do not clearly say."
)


def prompt(case: dict) -> str:
    return "\n\n".join(f"[{name}]\n{text}" for name, text in documents(case).items() if text)


def parse(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise ValueError("the model reply has no JSON object")
    obj = json.loads(m.group(0))
    if not isinstance(obj, dict):
        raise ValueError("the model reply is not a JSON object")
    return obj


def _squash(s: str) -> str:
    return " ".join(s.lower().split())


def merge(case: dict, fields: list[dict], reply: dict) -> list[dict]:
    """Returns one note per asked field; edits `fields` in place when the model disagrees."""
    source = _squash("\n".join(documents(case).values()))
    by = {f["name"]: f for f in fields}
    notes = []
    for name in ASKED:
        got = reply.get(name)
        got = got if isinstance(got, dict) else {}
        value, quote = got.get("value"), str(got.get("quote") or "")
        label = FIELDS[name][0]
        if value in (None, "", "null"):
            notes.append({"field": label, "verdict": "no answer", "detail": "the model said it is not stated"})
            continue
        value = str(value).strip().lstrip("$").lower()
        if not quote or _squash(quote) not in source:
            notes.append({"field": label, "verdict": "rejected", "detail": f"quote not found in the documents: {quote or '(none)'}"})
            continue
        ours = by[name]["value"]
        if ours is not None and value == str(ours).lower():
            notes.append({"field": label, "verdict": "agrees", "detail": quote})
            continue
        notes.append({"field": label, "verdict": "disagrees", "detail": f"model read {value!r} from: {quote}"})
        if ours is not None:
            by[name]["confidence"] = min(by[name]["confidence"], 0.5)
            by[name]["reason"] = f"model read {value}, rules read {ours}"
    return notes


def second_read(case: dict, fields: list[dict], visitor: str = "") -> dict:
    try:
        r = llm.chat(SYSTEM, prompt(case), visitor, max_tokens=260)
        notes = merge(case, fields, parse(r["text"]))
    except (llm.GatewayUnavailable, ValueError) as exc:
        return {"used": False, "label": f"No usable model answer ({exc}). Showing the rules reader only.", "notes": []}
    tier = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
    return {"used": True, "label": f"Second read by {tier}, prompt {PROMPT_VERSION}. Every quote checked by code.", "notes": notes}
