"""Declarative rules, kept as data so they read like Salesforce validation rules and
assignment/Flow decisions: a change is a table edit, not a code path."""
from __future__ import annotations

import re

CATEGORIES = ["billing_question", "access_problem", "document_request", "matter_status",
              "data_correction", "complaint", "other"]
PRIORITIES = ["Low", "Medium", "High", "Urgent"]
ORIGINS = ["Web", "Email", "Phone"]
QUEUES = ["Billing Desk", "Access and Security", "Records", "Escalations", "General Service", "Triage"]

# first match wins, evaluated top to bottom (like an assignment rule's entry order)
ROUTING = [
    {"name": "R1 urgent goes to escalations", "priority": ["Urgent"], "queue": "Escalations"},
    {"name": "R2 complaints go to escalations", "category": ["complaint"], "queue": "Escalations"},
    {"name": "R3 access problems", "category": ["access_problem"], "queue": "Access and Security"},
    {"name": "R4 billing", "category": ["billing_question"], "queue": "Billing Desk"},
    {"name": "R5 documents and corrections", "category": ["document_request", "data_correction"],
     "queue": "Records"},
    {"name": "R6 matter status", "category": ["matter_status"], "queue": "General Service"},
]
DEFAULT_QUEUE = "Triage"

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def validate(case: dict) -> list[dict]:
    errs = []

    def bad(code: str, msg: str, field: str):
        errs.append({"errorCode": code, "message": msg, "fields": [field]})

    subject = (case.get("subject") or "").strip()
    desc = (case.get("description") or "").strip()
    if len(subject) < 5:
        bad("FIELD_CUSTOM_VALIDATION_EXCEPTION", "VR1: Subject must be at least 5 characters.", "subject")
    if len(desc) < 20:
        bad("FIELD_CUSTOM_VALIDATION_EXCEPTION", "VR2: Description must be at least 20 characters.", "description")
    if not EMAIL.match(case.get("contact_email") or ""):
        bad("FIELD_CUSTOM_VALIDATION_EXCEPTION", "VR3: Contact email is not a valid address.", "contact_email")
    if case.get("origin") not in ORIGINS:
        bad("INVALID_OR_NULL_FOR_RESTRICTED_PICKLIST", f"VR4: Origin must be one of {ORIGINS}.", "origin")
    if case.get("priority") in ("High", "Urgent") and not (case.get("matter_number") or "").strip():
        bad("FIELD_CUSTOM_VALIDATION_EXCEPTION", "VR5: High and Urgent cases need a matter number.", "matter_number")
    return errs


def route(case: dict) -> dict:
    for r in ROUTING:
        if case.get("priority") in r.get("priority", [case.get("priority")]) and \
           case.get("category") in r.get("category", [case.get("category")]):
            return {"queue": r["queue"], "rule": r["name"]}
    return {"queue": DEFAULT_QUEUE, "rule": "default: no rule matched"}


PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
    ("PHONE", re.compile(r"(?:\+?\d{1,2}[ .-])?\(?\d{3}\)?[ .-]?\d{3}[ .-]\d{4}\b")),
]


def redact(text: str) -> tuple[str, dict]:
    counts: dict[str, int] = {}
    for label, pat in PATTERNS:
        text, n = pat.subn(f"[{label}]", text)
        if n:
            counts[label] = n
    return text, counts
