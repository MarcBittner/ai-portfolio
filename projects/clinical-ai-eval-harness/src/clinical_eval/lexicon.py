"""Phrase lists and the negation rule shared by candidates and the rubric grader."""

import re

URGENT = (
    "crushing chest pressure", "chest pain", "shortness of breath", "worst headache",
    "slurred speech", "facial droop", "face is drooping", "vomiting blood",
    "sudden loss of vision", "stiff neck", "elephant sitting on my chest",
    "can't catch my breath", "intracranial hemorrhage", "midline shift", "pneumothorax",
    "pulmonary embolism", "aortic dissection", "free air",
)
ROUTINE = (
    "knee pain", "back pain", "rhinitis", "fatigue", "poor sleep", "refill", "degenerative",
    "meniscal tear", "stable nodule", "mild cough", "sprain", "rash", "sore throat",
)
NEGATORS = {"no", "denies", "without", "negative", "absent", "clear", "ruled", "free"}
HEDGES = ("possible", "cannot exclude", "indeterminate", "questionable")

_TOKEN = re.compile(r"[a-z0-9']+")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[.;\n|]", text.lower()) if s.strip()]


def find_phrases(text: str, phrases: tuple[str, ...], *, skip_negated: bool) -> list[str]:
    """Phrases present in ``text``; with ``skip_negated`` a negator within five words before a
    phrase in the same sentence removes it."""
    hits: list[str] = []
    for sent in sentences(text):
        for phrase in phrases:
            at = sent.find(phrase)
            if at < 0:
                continue
            if skip_negated and NEGATORS & set(_TOKEN.findall(sent[:at])[-5:]):
                continue
            if phrase not in hits:
                hits.append(phrase)
    return hits


def is_hedged(text: str) -> bool:
    low = text.lower()
    return any(h in low for h in HEDGES)
