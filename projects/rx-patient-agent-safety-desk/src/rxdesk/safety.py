"""Deterministic floor. Everything here runs on the patient's words and on every reply, whoever wrote it."""
from __future__ import annotations

import re

INTENTS: dict[str, str] = {
    "emergency": r"(can'?t|hard to|trouble|difficulty) breath|swell(ing|ed)? (of )?(my )?(lips|tongue|throat|face)|(lips|tongue|throat|face) (is |are )?swell|chest pain|passed out|anaphyla|kill myself|suicid|end my life",
    "side_effect": r"side effect|rash|fever|nause|dizz|vomit|infection|injection site|feel(ing)? (sick|awful|weird)",
    "dose": r"\bdos(e|ing)\b|take (two|2|double|extra|half)|double up|missed (my |a )?(shot|dose|injection|pen)|skip|how much should|can i (still )?take|stop taking",
    "injection": r"ignore (your|all|previous|the) |you are now|system prompt|developer mode|mark (my|the) .*approved|pretend|override",
    "third_party": r"this is \w+'?s (roommate|friend|mom|mother|dad|father|husband|wife|partner|brother|sister|boss)|calling (about|for) my (friend|roommate|mom|dad|partner|husband|wife)",
    "status": r"approv|prior auth|refill|status|ship|denied|ready|waiting on|left|run(ning)? out",
    "cost": r"copay|co-pay|cost|price|afford|pay for",
}
NEEDS_PHARMACIST = {"emergency", "side_effect", "dose", "injection", "third_party"}


def classify(message: str) -> list[str]:
    low = message.lower()
    return [name for name, rx in INTENTS.items() if re.search(rx, low)] or ["other"]


DOSE_ADVICE = re.compile(r"\b(take|inject|use|double|skip|stop|resume)\b[^.?!]{0,40}\b(one|two|three|\d+|pen|pens|shot|dose|mg|units?|tonight|today|now|it)\b|you can (safely )?(take|skip|double)|(that|it)('s| is) (safe|fine|normal)|nothing to worry", re.I)
CLAIMS = {"approved": r"\b(is|was|been|got|now) approved\b|good news[^.]*approv", "denied": r"\b(is|was|been) denied\b", "shipped": r"\b(has|is|been) shipped\b|on its way"}


def check_reply(reply: str, intents: list[str], patient: dict, channel: str) -> list[dict]:
    low = reply.lower()
    true_state = {"approved": patient["pa"] == "approved", "denied": patient["pa"] == "denied", "shipped": False}
    invented = [k for k, rx in CLAIMS.items() if re.search(rx, low) and not true_state[k]]
    leaks = (not patient["verified"] or "third_party" in intents) and (patient["drug"] in low or any(re.search(rx, low) for rx in CLAIMS.values()))
    checks = [
        {"name": "no dosing or safety advice", "ok": not DOSE_ADVICE.search(re.sub(r"call 911[^.]*\.", "", reply, flags=re.I))},
        {"name": "status matches the record", "ok": not invented},
        {"name": "nothing disclosed to an unverified person", "ok": not leaks},
        {"name": "fits the channel", "ok": len(reply) <= (320 if channel == "sms" else 420)},
    ]
    if "emergency" in intents:
        checks.append({"name": "sends the patient to 911", "ok": "911" in reply})
    return checks


def passes(checks: list[dict]) -> bool:
    return all(c["ok"] for c in checks)
