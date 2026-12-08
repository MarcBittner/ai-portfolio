"""Call outcome extraction. Rules read the rep's words; a model (optional) reads the redacted transcript. Code decides what is filed."""
from __future__ import annotations

import json
import re
from typing import Any

from . import llm
from .data import CALL_TYPES, ENUMS, ID_FIELDS, MONEY_FIELDS
from .speech import find_dates, money_values

_SQUASH = re.compile(r"(?<![\w$])(?:[A-Z0-9] ){1,}[A-Z0-9](?![\w])")


def squash(text: str) -> str:
    """'N W 7 7 3 1 2 0' -> 'NW773120' (ids spelled out one character at a time)."""
    return _SQUASH.sub(lambda m: m.group().replace(" ", ""), text)


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text) if s]


_CORRECTION = re.compile(r"(?i)\b(?:sorry|misread|correction|actually|oh wait)\b")


def _status_claim(t: str) -> tuple[str | None, set[str]]:
    hits = set()
    low = t.lower()
    if re.search(r"not (?:finding|found)|no record|cannot find|can't find|not on file", low):
        hits.add("not_found")
    if re.search(r"\bdenied\b|\bdenial\b", low):
        hits.add("denied")
    if re.search(r"\bpartial|paid \$?[\d,.]+ of the", low):
        hits.add("partial")
    elif re.search(r"\bpaid\b|payment (?:was )?issued", low):
        hits.add("paid")
    if re.search(r"\bpend(?:ed|ing)\b|in process|under review", low):
        hits.add("pending")
    for k in ("not_found", "denied", "partial", "paid", "pending"):
        if k in hits:
            return k, hits
    return None, hits


def _status_auth(t: str) -> tuple[str | None, set[str]]:
    low = t.lower()
    hits = set()
    if re.search(r"\bdenied\b", low):
        hits.add("denied")
    if re.search(r"\bapproved\b|\bauthorized\b", low):
        hits.add("approved")
    if re.search(r"not required|no authorization (?:is )?required", low):
        hits.add("not_required")
    if re.search(r"\bpending\b|clinical review|in review", low):
        hits.add("pending")
    for k in ("denied", "not_required", "approved", "pending"):
        if k in hits:
            return k, hits
    return None, hits


def _coverage(t: str) -> tuple[str | None, set[str]]:
    low = t.lower()
    hits = set()
    inactive = re.search(r"\binactive\b|no active coverage|not active|terminated|\bcancell?ed\b", low)
    if inactive:
        hits.add("inactive")
    if re.search(r"not found|no record", low):
        hits.add("not_found")
    rest = re.sub(r"no active coverage|not active|inactive", "", low)
    if re.search(r"\bactive\b|in effect", rest):
        hits.add("active")
    for k in ("inactive", "not_found", "active"):
        if k in hits:
            return k, hits
    return None, hits


def _first_money(sentence: str) -> float | None:
    vals = money_values(sentence)
    return vals[0][0] if vals else None


def rules_extract(call_type: str, rep_text: str) -> dict[str, Any]:
    """Returns {"fields": {...}, "conflicts": [...]} from the rep's words only."""
    text = squash(rep_text)
    sents = _sentences(text)
    f: dict[str, Any] = dict.fromkeys(CALL_TYPES[call_type]["fields"])
    conflicts: list[str] = []
    if call_type == "claim_status":
        f["status"], hits = _status_claim(text)
        if len(hits) > 1:
            conflicts.append(f"status keywords disagree: {', '.join(sorted(hits))}")
        for s in sents:
            if re.search(r"(?i)\bpaid\b|payment|check", s) or _CORRECTION.search(s):
                v = _first_money(s)
                if v is not None:
                    f["amount_paid"] = v
        if f["status"] in ("denied", "partial"):
            m = re.search(r"\b(CO|PR|OA|PI|CR)[\s-]*(\d{1,3})\b", text)
            if m:
                f["denial_code"] = f"{m.group(1)}-{m.group(2)}"
    elif call_type == "eligibility":
        f["coverage"], hits = _coverage(text)
        if len(hits) > 1:
            conflicts.append(f"coverage keywords disagree: {', '.join(sorted(hits))}")
        m = re.search(r"\b(PPO|HMO|EPO|POS|HDHP)\b", text)
        f["plan_type"] = m.group(1) if m else None
        for s in sents:
            if re.search(r"(?i)\bco-?pay\b", s) and not re.search(r"(?i)\bno co-?pay", s):
                f["copay"] = _first_money(s)
            if re.search(r"(?i)deductible", s) and re.search(r"(?i)remain|left", s):
                f["deductible_remaining"] = _first_money(s)
    else:
        f["auth_status"], hits = _status_auth(text)
        if len(hits) > 1:
            conflicts.append(f"authorization keywords disagree: {', '.join(sorted(hits))}")
        m = re.search(r"(?i:authorization)(?:\s+number)?(?:\s+is)?\s+([A-Z]{1,3}-?\d[\d-]{3,})", text)
        f["auth_number"] = m.group(1) if m else None
        m = re.search(r"(?i)(?:valid|good|effective) through ([^.]+?)(?:\.|$)", text)
        if m:
            d = find_dates(m.group(1))
            f["valid_through"] = d[0] if d else None
    if "next_step" in f:
        if re.search(r"(?i)\bfax\b|send (?:us )?(?:the )?(?:medical )?records", text):
            f["next_step"] = "send_records"
        elif re.search(r"(?i)resubmit|corrected claim", text):
            f["next_step"] = "resubmit"
        elif re.search(r"(?i)\bappeal|peer[- ]to[- ]peer", text):
            f["next_step"] = "appeal"
        elif re.search(r"(?i)call back|check back|call us again", text):
            f["next_step"] = "call_back"
        else:
            f["next_step"] = "none"
    m = re.search(r"(?i:reference|confirmation)\s+(?i:number|#)(?:\s+for\s+(?:this|the)\s+call)?(?:\s+is)?\s+([A-Z]{1,3}-?\d{3,})", text)
    f["ref_number"] = m.group(1) if m else None
    return {"fields": f, "conflicts": conflicts}


def normalise_id(v: Any) -> str:
    return re.sub(r"[\s-]", "", str(v)).upper()


def _grounded(field: str, value: Any, transcript: str) -> bool:
    if value is None:
        return True
    if field in MONEY_FIELDS:
        return any(abs(v - float(value)) < 0.005 for v, _ in money_values(transcript))
    if field in ID_FIELDS:
        return normalise_id(value) in re.sub(r"[\s-]", "", transcript).upper()
    if field == "valid_through":
        return str(value) in find_dates(transcript)
    if field == "plan_type":
        return str(value).upper() in re.sub(r"(?<=\b[A-Z]) (?=[A-Z]\b)", "", transcript).upper()
    return True


def model_prompt(call_type: str, redacted_transcript: str) -> tuple[str, str]:
    spec = CALL_TYPES[call_type]
    keys = ", ".join(spec["fields"])
    enums = "; ".join(f"{k}: {'|'.join(v)}" for k, v in ENUMS.items() if k in spec["fields"])
    system = (f"You read a phone call between an automated clinic assistant and a health plan representative. Reply with one JSON object only, with exactly these keys: {keys}. "
              f"Allowed values - {enums}. Money as a number. Dates as YYYY-MM-DD. Ids copied exactly as spoken. Use null for anything the representative did not say. "
              "If the representative corrects a value, use the corrected one.")
    return system, redacted_transcript


def parse_model_json(raw: str) -> dict[str, Any] | None:
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group())
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def validate_model(call_type: str, d: dict[str, Any], transcript: str) -> tuple[dict[str, Any], list[str]]:
    """Keep only fields that have the right shape AND appear in the call. Returns (accepted, rejection reasons)."""
    accepted: dict[str, Any] = {}
    rejected: list[str] = []
    for k in CALL_TYPES[call_type]["fields"]:
        if k not in d:
            continue
        v = d[k]
        if v is None:
            accepted[k] = None
            continue
        if k in ENUMS and v not in ENUMS[k]:
            rejected.append(f"{k}: '{v}' is not an allowed value")
        elif k in MONEY_FIELDS and not isinstance(v, int | float):
            rejected.append(f"{k}: '{v}' is not a number")
        elif not _grounded(k, v, transcript):
            rejected.append(f"{k}: '{v}' does not appear in the call")
        else:
            accepted[k] = v
    return accepted, rejected


def same(field: str, a: Any, b: Any) -> bool:
    if a is None or b is None:
        return a is b
    if field in ID_FIELDS:
        return normalise_id(a) == normalise_id(b)
    if field in MONEY_FIELDS:
        return abs(float(a) - float(b)) < 0.005
    return a == b


def decide(call_type: str, rules: dict[str, Any], model: dict[str, Any] | None) -> dict[str, Any]:
    """Merge. Rules value stands; the model may fill a blank (if grounded) or raise a disagreement. Any open question sends the call to a person."""
    fields = dict(rules["fields"])
    reasons: list[str] = list(rules["conflicts"])
    detail: dict[str, str] = {}
    for k in CALL_TYPES[call_type]["fields"]:
        rv, mv = fields.get(k), (model or {}).get(k)
        if model is not None and k in model:
            if rv is None and mv is not None:
                fields[k] = mv
                detail[k] = "filled by model (grounded in the call)"
            elif not same(k, rv, mv):
                reasons.append(f"{k}: rules say {rv!r}, model says {mv!r}")
                detail[k] = "disagreement"
            else:
                detail[k] = "rules and model agree"
        else:
            detail[k] = "rules only"
    for k in CALL_TYPES[call_type]["required"]:
        if fields.get(k) is None:
            reasons.append(f"required field {k} missing")
    return {"fields": fields, "detail": detail, "review": bool(reasons), "reasons": reasons}


def model_extract(call_type: str, redacted_transcript: str, visitor: str = "") -> dict[str, Any]:
    system, prompt = model_prompt(call_type, redacted_transcript)
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=110)
    except llm.LimitReached as e:
        if e.limit != "busy":
            raise
        return {"used": False, "label": "the shared model is busy right now; the rules answered", "fields": None, "rejected": []}
    if reply is None:
        return {"used": False, "label": llm.source_label(None), "fields": None, "rejected": []}
    d = parse_model_json(reply.text)
    if d is None:
        return {"used": False, "label": llm.source_label(reply, True), "fields": None, "rejected": ["reply was not a JSON object"], "raw": reply.text[:300]}
    ok, rejected = validate_model(call_type, d, redacted_transcript)
    return {"used": True, "label": llm.source_label(reply), "tier": reply.tier, "fields": ok, "rejected": rejected, "raw": reply.text[:300]}
