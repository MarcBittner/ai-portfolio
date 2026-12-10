"""The follow-up workflow. Code picks the action; a model may only word the patient message."""
from __future__ import annotations

import json
import re

from . import llm
from .vision import PRODUCTION, analyse

ACTIONS = ("continue_plan", "retake_photo", "message_patient", "see_this_week", "see_today")
RANK = {a: i for i, a in enumerate(ACTIONS)}
REDNESS_WATCH, REDNESS_VISIT = 4.0, 9.0
OPACITY_NEW = 1.0

MESSAGES = {
    "continue_plan": "Thanks for the photo. Keep using your drops as prescribed and send the next one on schedule.",
    "retake_photo": "We could not read that photo. Please take it again facing a window, holding the phone still.",
    "message_patient": "Your eye looks a little redder than at the start. Keep using your drops and send another photo in two days.",
    "see_this_week": "We see a change in your eye that your optometrist should look at. Please book a visit this week.",
    "see_today": "Please contact your eye clinic today. Stop wearing contact lenses until you have been seen.",
}


def assess(patient: dict, history: list[dict], new: dict, version: str = PRODUCTION) -> dict:
    """history is the earlier weeks, oldest first; new is the photo and report just received."""
    now = analyse(new["shot"], version)
    base = next((m for m in (analyse(w["shot"], version) for w in history) if m["usable"]), None)
    trace, findings = [], []
    floor = "continue_plan"

    def raise_to(action: str, why: str) -> None:
        nonlocal floor
        findings.append({"action": action, "why": why})
        if RANK[action] > RANK[floor]:
            floor = action

    trace.append({"step": "photo quality", "result": "usable" if now["usable"] else ", ".join(now["problems"])})
    if not now["usable"]:
        raise_to("retake_photo", "photo is " + " and ".join(now["problems"]))
    elif base:
        d_red = round(now["redness"] - base["redness"], 1)
        d_op = round(now["opacity"] - base["opacity"], 1)
        trace.append({"step": "compare to first photo",
                      "result": f"redness {base['redness']} to {now['redness']}, "
                                f"cornea opacity {base['opacity']}% to {now['opacity']}%"})
        if d_op >= OPACITY_NEW:
            if patient["contact_lens"] or new["pain"] >= 4:
                raise_to("see_today", f"new pale spot on the cornea (+{d_op}%) with contact lens use or pain")
            else:
                raise_to("see_this_week", f"new pale spot on the cornea (+{d_op}%)")
        if d_red >= REDNESS_VISIT:
            raise_to("see_this_week", f"redness up {d_red} points since the first photo")
        elif d_red >= REDNESS_WATCH:
            raise_to("message_patient", f"redness up {d_red} points since the first photo")

    reported = []
    if new["vision_worse"]:
        raise_to("see_today", "patient reports worse vision")
        reported.append("worse vision")
    if new["pain"] >= 7:
        raise_to("see_today", f"pain {new['pain']} out of 10")
    elif new["pain"] >= 4:
        raise_to("see_this_week", f"pain {new['pain']} out of 10")
    if new["light_sensitive"]:
        raise_to("see_this_week", "new light sensitivity")
        reported.append("light sensitivity")
    trace.append({"step": "symptom screen",
                  "result": f"pain {new['pain']}/10" + (", " + ", ".join(reported) if reported else "")})
    trace.append({"step": "drop use", "result": f"{round(new['adherence'] * 100)}% of doses logged"})
    if new["adherence"] < 0.6:
        raise_to("message_patient", f"only {round(new['adherence'] * 100)}% of doses taken")
    trace.append({"step": "proposed action", "result": floor.replace("_", " ")})
    return {
        "action": floor,
        "findings": findings,
        "trace": trace,
        "metrics": now,
        "baseline": base,
        "message": MESSAGES[floor],
        "message_source": "built-in template",
    }


SYSTEM = (
    "You write a short text message from an eye clinic to a patient. Plain words, two sentences, under 45 words. "
    "No diagnosis, no drug names, no numbers. Follow the required action exactly. "
    'Reply only with JSON: {"message": "..."}'
)
_BANNED = re.compile(r"\d|infection|ulcer|keratitis|diagnos|nothing to worry|no need|don't need|do not need", re.I)
_REQUIRED = {"see_today": r"\btoday\b", "see_this_week": r"\bweek\b", "retake_photo": r"photo|picture"}


def check_message(text: str, action: str) -> str | None:
    """Returns why a model message is rejected, or None."""
    if not text or len(text) > 320:
        return "empty or too long"
    if _BANNED.search(text):
        return "contains a number, a diagnosis or false reassurance"
    need = _REQUIRED.get(action)
    if need and not re.search(need, text, re.I):
        return "drops the required action"
    return None


def draft_with_model(result: dict, visitor: str = "") -> dict:
    action = result["action"]
    # The findings are not sent: a small model copies their numbers into the patient message.
    try:
        reply = llm.chat(SYSTEM, f"Rewrite this message warmly in your own words, keeping every instruction: {MESSAGES[action]}",
                         visitor, max_tokens=110)
    except llm.LimitReached:
        return {"message": MESSAGES[action], "source": "built-in template (free model limit reached)"}
    if reply is None:
        return {"message": MESSAGES[action], "source": "built-in template (no model answered)"}
    try:
        text = json.loads(reply.text[reply.text.index("{"): reply.text.rindex("}") + 1])["message"].strip()
    except (ValueError, KeyError, AttributeError, TypeError):
        return {"message": MESSAGES[action], "source": "built-in template (model reply was not valid)"}
    rejected = check_message(text, action)
    if rejected:
        return {"message": MESSAGES[action], "source": f"built-in template (model draft rejected: {rejected})",
                "rejected_draft": text[:320]}
    return {"message": text, "source": llm.source_label(reply)}
