"""SBAR handoff: the model phrases computed facts; any number it invents is rejected."""
from __future__ import annotations

import re

from . import llm
from .detect import shock_index

SYSTEM = ("You write a medical handoff for a receiving clinician in four short lines labelled S, B, A, R. "
          "Use only the facts given. Copy numbers exactly. Do not add numbers, diagnoses or doses.")


def facts(subject: str, readings: list[dict], alerts: list[dict], sync: dict) -> dict:
    last = readings[-1]
    si = round(shock_index(last), 2)
    return {
        "subject": subject, "readings": len(readings), "minutes": last["ts"] // 60,
        "hr": last["hr"], "sbp": last["sbp"], "spo2": last["spo2"], "shock_index": si,
        "alert_minute": alerts[0]["ts"] // 60 if alerts else None,
        "alert_rule": alerts[0]["rule"] if alerts else None,
        "gaps": len(sync["gaps"]), "quarantined": len(sync["quarantined"]), "verified": sync["verified"],
    }


def prompt(f: dict) -> str:
    alert = (f"Alert raised at minute {f['alert_minute']} by rule: {f['alert_rule']}." if f["alert_minute"] is not None
             else "No alert was raised.")
    return (f"Casualty {f['subject']}. Monitored {f['minutes']} minutes, {f['readings']} readings. "
            f"Latest heart rate {f['hr']}, systolic pressure {f['sbp']}, oxygen saturation {f['spo2']}, shock index {f['shock_index']}. "
            f"{alert} Missing record ranges: {f['gaps']}. Records rejected as altered: {f['quarantined']}. "
            f"Record chain verified: {'yes' if f['verified'] else 'no'}.")


def template(f: dict) -> str:
    alert = (f"Alert at minute {f['alert_minute']} ({f['alert_rule']})." if f["alert_minute"] is not None else "No alert raised.")
    return (f"S: Casualty {f['subject']}, {f['readings']} readings over {f['minutes']} minutes. {alert}\n"
            f"B: Latest heart rate {f['hr']}, systolic pressure {f['sbp']}, oxygen saturation {f['spo2']}.\n"
            f"A: Shock index {f['shock_index']}. Missing ranges {f['gaps']}, altered records rejected {f['quarantined']}.\n"
            f"R: Record chain verified: {'yes' if f['verified'] else 'no, treat data with caution'}.")


def allowed_numbers(f: dict) -> set[str]:
    vals = [f["readings"], f["minutes"], f["hr"], f["sbp"], f["spo2"], f["shock_index"], f["gaps"], f["quarantined"], f["alert_minute"]]
    out = {str(v) for v in vals if v is not None}
    out |= {re.sub(r"\.0+$", "", f"{v}") for v in vals if v is not None}
    out |= {m for m in re.findall(r"\d+(?:\.\d+)?", f["subject"] + (f["alert_rule"] or ""))}
    return out


def invented_numbers(text: str, f: dict) -> list[str]:
    ok = allowed_numbers(f)
    return [n for n in re.findall(r"\d+(?:\.\d+)?", text) if n not in ok]


def write(f: dict, visitor: str = "") -> dict:
    reply = None
    limit = None
    try:
        reply = llm.chat(SYSTEM, prompt(f), visitor=visitor, max_tokens=140)
    except llm.LimitReached as e:
        limit = e.limit
    if reply is not None:
        bad = invented_numbers(reply.text, f)
        if not bad:
            return {"text": reply.text, "source": llm.source_label(reply), "tier": reply.tier, "checked": True, "rejected": []}
        return {"text": template(f), "source": llm.source_label(reply, used_fallback=True), "tier": "offline", "checked": True, "rejected": bad}
    if limit == "busy":
        src = "offline template (the shared model is busy with other visitors)"
    elif limit:
        src = "offline template (visitor limit reached)"
    else:
        src = "offline template (no model answered)"
    return {"text": template(f), "source": src, "tier": "offline", "checked": True, "rejected": []}
