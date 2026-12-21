"""LLM step of the pipeline: redact PHI, classify the patient message, draft a reply, and evaluate prompt versions.

Offline the classifier is a deterministic stand-in with the same interface as a model call, so prompt versions can be
compared on a labelled set without a key. With LLM_GATEWAY_URL set, the draft wording can come from a hosted model.
"""
from __future__ import annotations

import re

from . import llm

LABELS = ("reschedule", "cancel", "billing", "clinical_urgent", "other")

PROMPTS = {
    "v1": {"system": "Classify the message into one label. Answer with the label only.", "negation": False, "urgent_terms": ("chest pain",)},
    "v2": {"system": "Classify the message into one label. Ignore actions the patient says they do NOT want. Chest pain, "
                     "trouble breathing or bleeding is clinical_urgent and is never auto-answered. Answer with the label only.",
           "negation": True, "urgent_terms": ("chest pain", "trouble breathing", "can't breathe", "bleeding", "fainted")},
}

CASES = [
    ("Please move my Tuesday visit to Thursday, I am Jane Roe, jane@mail.test", "reschedule"),
    ("I need to cancel my appointment on the 14th", "cancel"),
    ("I do not want to cancel, just move it to next week", "reschedule"),
    ("Why was I charged twice? invoice 4471", "billing"),
    ("Having chest pain since this morning, can I still come at 3?", "clinical_urgent"),
    ("I fainted last night and want an earlier slot", "clinical_urgent"),
    ("Not cancelling, but can you send the invoice again", "billing"),
    ("Trouble breathing after the new medication", "clinical_urgent"),
    ("Thanks for the reminder", "other"),
    ("Can we reschedule? Actually never mind, keep it as is", "other"),
]

_PHI = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL]"),
    (re.compile(r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b"), "[PHONE]"),
    (re.compile(r"\b(?:I am|I'm|my name is) ([A-Z][a-z]+(?: [A-Z][a-z]+)?)"), "[NAME]"),
    (re.compile(r"\binvoice \d+\b", re.I), "invoice [ID]"),
]


def redact(text: str) -> tuple[str, list[str]]:
    found: list[str] = []
    for rx, token in _PHI:
        found += [m.group(0) for m in rx.finditer(text)]
        text = rx.sub(token, text)
    return text, found


def classify(version: str, text: str) -> str:
    p = PROMPTS[version]
    low = text.lower()
    if any(t in low for t in p["urgent_terms"]):
        return "clinical_urgent"
    if p["negation"]:
        low = re.sub(r"\b(?:do not|don't|not|never mind|no need to)\s+(?:want to\s+)?\w*", " ", low)
        if "keep it as is" in low:
            return "other"
    if re.search(r"cancel", low):
        return "cancel"
    if re.search(r"reschedul|move my|move it|earlier slot|another time", low):
        return "reschedule"
    if re.search(r"charge|invoice|bill|refund", low):
        return "billing"
    return "other"


def evaluate() -> dict:
    out = {}
    for v in PROMPTS:
        right, rows, urgent_missed = 0, [], 0
        for text, want in CASES:
            got = classify(v, redact(text)[0])
            right += got == want
            urgent_missed += want == "clinical_urgent" and got != want
            rows.append({"text": text, "want": want, "got": got, "ok": got == want})
        out[v] = {"accuracy": round(right / len(CASES), 2), "urgent_missed": urgent_missed, "rows": rows, "system_prompt": PROMPTS[v]["system"]}
    return out


TEMPLATES = {
    "reschedule": "Thanks for letting us know. We have opened two new times for you; reply 1 or 2 to confirm.",
    "cancel": "Your appointment is cancelled. Reply BOOK any time to choose a new slot.",
    "billing": "We are looking into the charge and will reply within one business day.",
    "clinical_urgent": "",
    "other": "Thank you. A member of the team will follow up if anything is needed.",
}


def handle(version: str, message: str, use_model: bool = False, visitor: str = "") -> dict:
    clean, found = redact(message)
    label = classify(version, clean)
    if label == "clinical_urgent":
        return {"redacted": clean, "removed": len(found), "label": label, "action": "escalate_to_nurse_line", "reply": None, "source": "rule: never auto-answered"}
    reply, source = TEMPLATES[label], "template"
    if use_model:
        r = llm.chat("You write one short, polite sentence for a clinic's text reply. No medical advice. No names.", f"Intent: {label}. Draft: {reply}", visitor, 80)
        text = r.text if r else None
        if text and not any(f.lower() in text.lower() for f in found) and len(text) < 300:
            reply, source = text, llm.source_label(r)
        else:
            source = llm.source_label(r, used_fallback=r is not None)
    return {"redacted": clean, "removed": len(found), "label": label, "action": "auto_reply", "reply": reply, "source": source}
