"""Field extraction. Rules and a model both propose values; code verifies every value against a quote from the document."""
from __future__ import annotations

import re
from datetime import date

from . import llm

STATES = {"washington": "WA", "oregon": "OR", "texas": "TX", "idaho": "ID", "ohio": "OH", "colorado": "CO", "california": "CA", "florida": "FL", "arizona": "AZ"}
LABELS = {
    "insured_name": "Insured name", "state": "State", "revenue": "Annual revenue", "employees": "Employees",
    "occurrence_limit": "Per-occurrence limit", "aggregate_limit": "Aggregate limit", "effective_date": "Effective date",
    "loss_count": "Losses (count)", "loss_incurred": "Losses incurred",
}
REQUIRED = ["insured_name", "state", "revenue", "effective_date"]
MONEY_FIELDS = {"revenue", "occurrence_limit", "aggregate_limit", "loss_incurred"}
WORDS = {"no": 0, "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}

_MONEY = r"\$\s?[\d,]+(?:\.\d+)?\s?(?:[MmKk]\b|million\b)?"
_NAME = r"((?:[A-Z][A-Za-z&']+ ){1,5}(?:LLC|Inc|Clinic|Center|Co))\b"
RULES: dict[str, list[str]] = {
    "insured_name": [r"APPLICANT NAME: *(?P<v>.+)", rf"(?P<v>{_NAME})"],
    "state": [r"STATE: *(?P<v>[A-Z]{2})\b", r", (?P<v>[A-Z]{2})\b", r"\bin (?P<v>Washington|Oregon|Texas|Idaho|Ohio|Colorado)\b"],
    "revenue": [rf"ANNUAL GROSS SALES: *(?P<v>{_MONEY})", rf"(?:sales (?:were )?(?:about )?|Revenue |Gross sales )(?P<v>{_MONEY})"],
    "employees": [r"NUMBER OF EMPLOYEES: *(?P<v>\d+)", r"(?P<v>\d+) employees"],
    "occurrence_limit": [rf"(?P<v>{_MONEY}) (?:per )?occurrence"],
    "aggregate_limit": [rf"(?P<v>{_MONEY}) aggregate"],
    "effective_date": [r"(?:EFFECTIVE DATE:|[Ee]ffective(?: date)?(?: needed)?:?) *(?P<v>\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})"],
    "loss_count": [r"(?P<v>\d+|one|two|three|No|no) (?:[a-z ]{0,20}?)(?:claims?|losses)\b"],
    "loss_incurred": [rf"(?:paid|incurred) (?P<v>{_MONEY})"],
}


def normalise(field: str, raw: str):
    """Typed value for a raw span, or None when the span is not a valid value of that type."""
    raw = raw.strip().rstrip(".,")
    if field in MONEY_FIELDS:
        m = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*(million|[mk])?\b", raw, re.I)
        if not m:
            return None
        mult = {"m": 1_000_000, "million": 1_000_000, "k": 1_000}.get((m.group(2) or "").lower(), 1)
        return int(round(float(m.group(1).replace(",", "")) * mult))
    if field in ("employees", "loss_count"):
        if raw.lower() in WORDS:
            return WORDS[raw.lower()]
        return int(raw) if raw.isdigit() else None
    if field == "effective_date":
        us = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", raw)
        iso = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", raw)
        if not (us or iso):
            return None
        y, mo, d = (us.group(3), us.group(1), us.group(2)) if us else iso.groups()
        try:
            return date(int(y), int(mo), int(d)).isoformat()
        except ValueError:
            return None
    if field == "state":
        return STATES.get(raw.lower()) or (raw if re.fullmatch(r"[A-Z]{2}", raw) else None)
    return " ".join(raw.split()) or None


def _line(text: str, start: int) -> str:
    a = text.rfind("\n", 0, start) + 1
    b = text.find("\n", start)
    return text[a: len(text) if b < 0 else b].strip()


def rules_extract(text: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for field, patterns in RULES.items():
        for i, pat in enumerate(patterns):
            # the loose name pattern only runs when no form label named the applicant
            if field == "insured_name" and i and out.get(field):
                break
            for m in re.finditer(pat, text):
                v = normalise(field, m.group("v"))
                if v is not None and not any(c["value"] == v for c in out.get(field, [])):
                    out.setdefault(field, []).append({"value": v, "quote": _line(text, m.start("v")), "by": "rules"})
                if field == "insured_name":
                    break
    return out


SYSTEM = ("You extract fields from an insurance submission. Reply with one line per field you can find, as "
          "field | value | exact quote copied from the document. Fields: insured_name, state, revenue, employees, "
          "occurrence_limit, aggregate_limit, effective_date (YYYY-MM-DD), loss_count, loss_incurred. Skip fields not stated. No other text.")


def _squash(s: str) -> str:
    return " ".join(s.split()).lower()


def parse_model(reply: str, doc: str) -> tuple[dict[str, list[dict]], list[dict]]:
    """Accept a model line if its quote supports the value, or the rules found the same value; then the rules' quote is the evidence."""
    ok: dict[str, list[dict]] = {}
    rejected: list[dict] = []
    hay = _squash(doc)
    known = rules_extract(doc)
    for line in reply.splitlines():
        parts = [p.strip().strip('"`*') for p in line.strip().lstrip("-* ").split("|")]
        if len(parts) != 3 or parts[0] not in LABELS:
            continue
        field, raw, quote = parts
        value = normalise(field, raw)
        reason = None
        if not quote or _squash(quote) not in hay:
            reason = "quote not found in the document"
        elif value is None:
            reason = "value is not a valid " + LABELS[field].lower()
        elif not _supported(field, value, quote):
            reason = "quote does not contain that value"
        found = next((c for c in known.get(field, []) if c["value"] == value), None) if reason else None
        if found:
            ok.setdefault(field, []).append({**found, "by": "model", "quote_by": "code"})
        elif reason:
            rejected.append({"field": field, "value": raw, "reason": reason})
        else:
            ok.setdefault(field, []).append({"value": value, "quote": quote, "by": "model"})
    return ok, rejected


def _supported(field: str, value, quote: str) -> bool:
    q = quote.lower()
    if field == "insured_name":
        return str(value).lower() in q
    if field == "state":
        return re.search(rf"\b{value}\b", quote) is not None or any(k in q for k, v in STATES.items() if v == value)
    if field in MONEY_FIELDS:
        if any(normalise(field, m) == value for m in re.findall(r"\d[\d,]*(?:\.\d+)?\s*(?:million\b|[mk]\b)?", q)):
            return True
        return "million" in q and not re.search(r"\d\s*million", q)  # spelled-out amounts go to review, never auto-accept
    if field == "effective_date":
        y, m, d = value.split("-")
        return y in q and (str(int(d)) in q or d in q)
    return any(normalise(field, w) == value for w in re.findall(r"[A-Za-z]+|\d+", quote))


def merge(rules: dict, model: dict) -> list[dict]:
    rows = []
    for field, label in LABELS.items():
        cands = rules.get(field, []) + model.get(field, [])
        values = list(dict.fromkeys(c["value"] for c in cands))
        sources = {c["by"] for c in cands}
        if not cands:
            status, why = "missing", "not stated; ask the broker"
        elif len(values) > 1:
            status, why = "conflict", "the sources give different values"
        elif sources == {"model"}:
            status, why = "review", "only the model found this"
        else:
            status, why = "accepted", "rules and model agree" if len(sources) == 2 else "matched by rules with a quote"
        rows.append({"field": field, "label": label, "status": status, "why": why, "required": field in REQUIRED,
                     "value": values[0] if len(values) == 1 else None, "candidates": cands})
    return rows


def run(text: str, use_model: bool = True, visitor: str = "") -> dict:
    reply, limited = None, False
    if use_model:
        try:
            reply = llm.chat(SYSTEM, text, visitor, max_tokens=280)
        except llm.LimitReached:
            limited = True
    model, rejected = parse_model(reply.text, text) if reply else ({}, [])
    label = "offline rules only" if not use_model else llm.source_label(reply)
    if limited:
        label = "offline rules only (hourly model allowance used up)"
    rows = merge(rules_extract(text), model)
    return {"fields": rows, "rejected": rejected, "model": label, "model_answered": reply is not None}


def export(rows: list[dict], decisions: dict[str, str]) -> dict:
    """Build the system-of-record payload. Open conflicts and missing required fields block it."""
    record, blockers, audit = {}, [], []
    for r in rows:
        field = r["field"]
        if field in decisions and str(decisions[field]).strip():
            v = normalise(field, str(decisions[field]))
            if v is None:
                blockers.append(f"{r['label']}: '{decisions[field]}' is not a valid value")
                continue
            record[field] = v
            audit.append(f"{r['label']} set by reviewer to {v}")
        elif r["status"] == "accepted":
            record[field] = r["value"]
        elif r["status"] in ("conflict", "review"):
            blockers.append(f"{r['label']}: needs a reviewer decision ({r['why']})")
        elif r["required"]:
            blockers.append(f"{r['label']}: required and not in the document")
    return {"ok": not blockers, "record": record if not blockers else None, "blockers": blockers, "audit": audit}
