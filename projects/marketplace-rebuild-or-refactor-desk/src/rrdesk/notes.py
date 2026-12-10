"""Reads engineers' notes. Keyword rules always run; a model can read the same notes."""

import re

LABELS = {
    "structural": "design cannot do what the business needs",
    "code": "tangled or duplicated code",
    "toil": "manual operations work",
    "waste": "paying for capacity not used",
    "preference": "an opinion with no measured problem",
}

# Order matters: a stated wish outranks any pain word in the same note.
RULES = [
    ("preference", r"would love|feels dated|everyone else|should probably|have not complained|nicer"),
    ("structural", r"cannot be represented|data model assumes|design has no way|can't support|cannot support"),
    ("code", r"copied|duplicated|tangled|import each other|breaks the"),
    ("toil", r"by hand|manual|restarts?|on call"),
    ("waste", r"sized for|over-?provisioned|idle|unused"),
]


def by_rules(note: str) -> dict:
    low = note.lower()
    for label, pattern in RULES:
        m = re.search(pattern, low)
        if m:
            return {"label": label, "quote": note[m.start() : m.end()]}
    return {"label": "unclear", "quote": ""}


def check_model_reading(note: str, label: object, quote: object) -> str:
    """Why a model's reading is refused, or '' when it may be shown."""
    if label not in LABELS:
        return f"label {label!r} is not one of the allowed labels"
    q = str(quote).strip().strip('".')
    if len(q) < 6 or q.lower() not in note.lower():
        return "the quoted words are not in the note"
    return ""
