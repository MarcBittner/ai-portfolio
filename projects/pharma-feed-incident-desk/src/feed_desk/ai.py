"""The model sees computed facts only, never file rows, and its numbers are checked against them."""
from __future__ import annotations

import re

from . import llm

SYS_CUST = ("You write a short status update from a data support team to a customer's data owner. "
            "Max 3 sentences. Use only the facts given. Do not mention any number that is not in the facts. Do not promise a fix time.")
SYS_RCA = ("You write a 2 sentence internal root-cause note for a support engineer. "
           "Use only the facts given and do not mention any number that is not in the facts.")


def facts(t: dict) -> str:
    lines = [f"Feed: {t['feed_label']}", f"Rows received: {t['rows']}", f"Priority: {t['priority']}",
             f"Cause: {t['cause'].replace('_', ' ')}", f"Owner: {t['owner']}",
             f"First response within {t['sla']['first_response_min']} minutes, resolution target {t['sla']['resolution_min']} minutes",
             f"Action: {t['action']}"]
    lines += [f"Finding: {f['detail']}" for f in t["findings"]]
    return "\n".join(lines)


def _numbers_ok(text: str, fact_text: str) -> bool:
    return set(re.findall(r"\d+", text)) <= set(re.findall(r"\d+", fact_text))


def _call(system: str, fact_text: str, fallback: str, visitor: str, max_tokens: int) -> dict:
    out = llm.chat(system, fact_text, fallback, visitor, max_tokens=max_tokens)
    if out["tier"] != "offline" and not _numbers_ok(out["text"], fact_text):
        return {"text": fallback, "tier": "offline", "label": "deterministic template (model stated a number not in the facts)"}
    return out


def customer_update(t: dict, visitor: str) -> dict:
    if t["cause"] == "clean":
        fb = f"Your {t['feed_label'].lower()} passed every check and has been loaded ({t['rows']} rows)."
    else:
        fb = (f"We received your {t['feed_label'].lower()} and it did not pass validation ({t['cause'].replace('_', ' ')}). "
              f"It is held and not loaded. {t['owner']} will respond within {t['sla']['first_response_min']} minutes.")
    return _call(SYS_CUST, facts(t), fb, visitor, 110)


def rca_note(t: dict, visitor: str) -> dict:
    fb = f"{t['priority']} {t['cause'].replace('_', ' ')} on {t['feed_label'].lower()}: " + " ".join(f["detail"] for f in t["findings"][:2])
    return _call(SYS_RCA, facts(t), fb, visitor, 90)
