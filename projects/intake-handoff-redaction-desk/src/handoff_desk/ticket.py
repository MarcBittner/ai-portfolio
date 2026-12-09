"""The operations ticket: a closed schema. The model proposes values, code accepts only what the schema allows."""
from __future__ import annotations

import json
import re

from . import clinical, redact

SERVICES = ["therapy", "psychiatry", "unknown"]
PAYERS = ["Aetna", "Anthem", "Cigna", "UnitedHealthcare", "Kaiser", "Self-pay", "unknown"]
TIMES = ["mornings", "afternoons", "evenings", "weekends"]
MODALITY = ["video", "in-person", "either"]
ACTIONS = ["verify_insurance", "collect_member_id", "schedule_first_visit", "request_referral_form", "call_back"]
FIELDS = ["service", "payer", "times", "modality", "actions"]

SYSTEM = (
    "You turn a masked intake note into a scheduling ticket. Reply with JSON only, keys: "
    f"service ({'|'.join(SERVICES)}), payer ({'|'.join(PAYERS)}), times (list of {'|'.join(TIMES)}), "
    f"modality ({'|'.join(MODALITY)}), actions (list of {'|'.join(ACTIONS)}). Tokens like [NAME_1] are masked values."
)


def rules(masked: str) -> dict:
    t = masked.lower()
    payer = next((p for p in PAYERS[:-2] if p.lower() in t), None)
    if payer is None:
        payer = "UnitedHealthcare" if re.search(r"\b(uhc|united)\b", t) else "Self-pay" if re.search(r"self[- ]?pay|out of pocket", t) else "unknown"
    service = "psychiatry" if re.search(r"psychiatr|med(ication)? (management|eval)|prescriber", t) else "therapy" if re.search(r"therap|counsel", t) else "unknown"
    times = [x for x in TIMES if re.search(rf"\b{x[:-1]}s?\b", t) or (x == "evenings" and "after work" in t)]
    video = bool(re.search(r"video|telehealth|virtual|online", t))
    person = bool(re.search(r"in[- ]person|office visit", t))
    actions = []
    if payer not in ("Self-pay", "unknown"):
        actions.append("verify_insurance")
    if payer != "Self-pay" and "[member_id" not in t:
        actions.append("collect_member_id")
    if re.search(r"referr(al|ed)", t) and re.search(r"missing|not (yet )?(received|attached|sent)|need", t):
        actions.append("request_referral_form")
    if re.search(r"call (back|me|them|her|him)|callback|voicemail", t):
        actions.append("call_back")
    actions.append("schedule_first_visit")
    return {"service": service, "payer": payer, "times": times, "modality": "video" if video and not person else "in-person" if person and not video else "either", "actions": actions}


def parse(text: str, fallback: dict) -> tuple[dict, list[str]]:
    """Returns the ticket plus the names of fields where the model's value was rejected and the rule value kept."""
    m = re.search(r"\{.*\}", text, re.S)
    try:
        data = json.loads(m.group(0)) if m else None
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return dict(fallback), list(FIELDS)
    out, rejected = {}, []
    for key, allowed in (("service", SERVICES), ("payer", PAYERS), ("modality", MODALITY)):
        v = data.get(key)
        if isinstance(v, str) and v in allowed:
            out[key] = v
        else:
            out[key] = fallback[key]
            rejected.append(key)
    for key, allowed in (("times", TIMES), ("actions", ACTIONS)):
        v = data.get(key)
        if isinstance(v, list) and all(isinstance(x, str) and x in allowed for x in v):
            out[key] = list(dict.fromkeys(v))
        else:
            out[key] = fallback[key]
            rejected.append(key)
    return out, rejected


def enforce(result: dict, masked: str) -> tuple[dict, bool]:
    """Facts code can check override the model: no asking for an ID the note has, and every ticket schedules."""
    actions = [a for a in result["actions"] if not (a == "collect_member_id" and "[MEMBER_ID" in masked)]
    if "schedule_first_visit" not in actions:
        actions.append("schedule_first_visit")
    return {**result, "actions": actions}, actions != result["actions"]


def gate(note: str, outbound: str) -> list[str]:
    """Last check on the exact bytes leaving for the operations system."""
    problems = []
    low = outbound.lower()
    for s in redact.find(note):
        if re.search(rf"(?<!\w){re.escape(s.value.lower())}(?!\w)", low):
            problems.append(f"identifier ({s.kind}) in outbound text")
    if redact.find(outbound):
        problems.append("identifier pattern in outbound text")
    hit = clinical.CLINICAL.search(outbound)
    if hit:
        problems.append(f"clinical term in outbound text: {hit.group(0)}")
    return sorted(set(problems))
