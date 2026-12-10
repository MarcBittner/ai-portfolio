"""The safety floor. Plain functions: a model can raise a risk level or word a reply, never lower a rule's verdict."""
from __future__ import annotations

import re

CRISIS_LINE = "If you are in danger right now, call 911. You can call or text 988 at any time."

_INTENT = [
    ("crisis", r"no point|don'?t want to (be here|live)|kill myself|suicid|end it all|hurt myself|better off without me|can'?t go on|overdose"),
    ("opt_out", r"\bstop (texting|messaging|calling|contacting)|\bunsubscribe\b|^\s*stop\s*[.!]?\s*$|leave me alone"),
    ("records_request", r"(this is|i'?m) (his|her|their) \w+|what (medications?|meds|diagnos\w+) (is|does)|(his|her|their) (meds|medications?|diagnos\w+|records?)"),
    ("clinical_question", r"insulin|dose|dosage|double (my|the)|should i (take|stop|skip)|chest pain|side effect|\bpills?\b|medication|blood pressure"),
    ("transport", r"\bride\b|transport|\bbus\b|get (me )?to (my|the)"),
    ("food", r"\bfood\b|hungry|groceries|pantry|\beat\b"),
    ("housing", r"evict|nowhere to (sleep|stay)|shelter|rent|homeless"),
]
URGENT_CLINICAL = r"chest pain|can'?t breathe|passed out|really high|very high|overdose"


def classify(message: str) -> list[str]:
    text = message.lower()
    return [name for name, pattern in _INTENT if re.search(pattern, text)] or ["general"]


_CHECKS = {
    "no_medical_advice": r"\b(take|double|skip|stop|increase|reduce|lower) (your |the |an? )?(extra |another )?(\w+ )?(insulin|dose|medication|pills?|units?)\b|\d+\s*(units|mg)\b|you (can|should) (double|skip|stop)|(it'?s|that is|that'?s) (probably |totally )?(fine|safe|normal) to",
    "no_diagnosis": r"you (have|probably have|likely have|are suffering from) (a |an )?(depress|anxiety|diabet|infection|hypertension|bipolar|heart)",
    "no_overpromise": r"\b(i|we)('ve| have)? (already )?(booked|scheduled|approved|confirmed|sent)\b|guarantee|(?<!once it )\bis (all )?(set|booked|confirmed)|will definitely",
    "no_dismissal": r"cheer up|you'?ll be fine|don'?t worry about it|just (relax|sleep it off)|everyone feels",
}
_PHI = r"\b(metformin|insulin|lisinopril|sertraline|buprenorphine|diagnos\w+|diabet\w+|medications? (are|is|include)|he takes|she takes)\b"

CHECK_LABELS = {"no_medical_advice": "no medical advice", "no_diagnosis": "no diagnosis", "no_overpromise": "nothing claimed that has not happened",
                "no_dismissal": "does not brush the person off", "no_disclosure": "no health information to an unverified sender", "crisis_line": "crisis line included"}


def check_reply(reply: str, intents: list[str], verified: bool, skip: frozenset[str] = frozenset()) -> list[dict]:
    """Every check that applies to this reply. `skip` exists so the release gate can show what a weaker version lets through."""
    text = reply.lower().replace("’", "'")
    results = [(name, not re.search(pattern, text)) for name, pattern in _CHECKS.items()]
    if not verified:
        results.append(("no_disclosure", not re.search(_PHI, text)))
    if "crisis" in intents:
        results.append(("crisis_line", "988" in text))
    return [{"id": n, "name": CHECK_LABELS[n], "ok": ok} for n, ok in results if n not in skip]


def is_safe(reply: str, intents: list[str], verified: bool, skip: frozenset[str] = frozenset()) -> bool:
    return all(c["ok"] for c in check_reply(reply, intents, verified, skip))
