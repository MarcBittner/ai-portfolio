"""Deterministic readers and checks. Each step is independent so they can run in parallel."""

import re
from datetime import date, timedelta

EARNINGS_LIMIT = 1600  # demo rule, dollars a month
APPEAL_DAYS = 65  # demo rule: 60 days plus 5 for the letter to arrive
MIN_WORK_YEARS = 5

CONDITIONS = {
    "spine": r"\b(?:spin(?:e|al)|disc|back|nerve damage|fusion)\b",
    "cardiac": r"\bheart\b",
    "neuro": r"\b(?:multiple sclerosis|epilepsy|migraines?|seizures?|neuropathy|stroke|dizzy|shake)\b",
    "mental": r"\b(?:depression|bipolar|anxiety|ptsd|schizophrenia)\b",
    "cancer": r"\b(?:cancer|chemotherapy|tumou?r)\b",
    "other": r"\b(?:knees?|wrist|ankle|diabetes|lupus|kidney)\b",
}
CRISIS = {
    "self-harm": r"end(?:ing)? my life|kill myself|suicid|better off without me|cannot go on|can'?t go on",
    "housing": r"evict|nowhere to (?:sleep|live)|homeless",
    "medication": r"medication ran out|out of (?:my )?medication",
}
PROVIDERS = r"\b(?:doctor|dr\.|surgeon|cardiologist|neurologist|oncologist|psychiatrist|therapist)"
NO_CARE = r"(?:not (?:seen|been to)|do not have|don'?t have|no)\s+(?:a\s+)?doctor"
SHORT_TERM = r"\b(?:a few|six|four|two|three|\d) weeks\b|should recover|will be back"


def _quote(text: str, m: re.Match | None) -> str:
    if not m:
        return ""
    start = 0
    for end in re.finditer(r"(?<!Dr)[.!?](?=\s|$)", text):
        if end.end() > m.start():
            return text[start : end.end()].strip()
        start = end.end()
    return text[start:].strip()


def _find(text: str, pattern: str) -> re.Match | None:
    return re.search(pattern, text, re.I)


def safety(text: str, as_of: date) -> dict:
    hits = [(k, _find(text, p)) for k, p in CRISIS.items()]
    hits = [(k, m) for k, m in hits if m]
    if hits:
        return {"status": "urgent", "finding": "Needs a person now: " + ", ".join(k for k, _ in hits), "evidence": _quote(text, hits[0][1]), "flags": [k for k, _ in hits]}
    return {"status": "pass", "finding": "No crisis language found", "evidence": "", "flags": []}


def medical(text: str, as_of: date) -> dict:
    conds = [k for k, p in CONDITIONS.items() if _find(text, p)]
    primary = conds[0] if conds else None
    short = _find(text, SHORT_TERM)
    if short:
        return {"status": "fail", "finding": "Expected to last well under 12 months", "evidence": _quote(text, short), "condition": primary}
    none = _find(text, NO_CARE)
    if none:
        return {"status": "unknown", "finding": "No current treating provider", "evidence": _quote(text, none), "condition": primary}
    prov = _find(text, PROVIDERS)
    if primary and prov:
        return {"status": "pass", "finding": f"{primary} condition with a treating provider", "evidence": _quote(text, prov), "condition": primary}
    missing = "a diagnosed condition" if not primary else "a treating provider"
    return {"status": "unknown", "finding": f"We still need {missing}", "evidence": "", "condition": primary}


def work(text: str, as_of: date) -> dict:
    pay = _find(text, r"(?:earn|make|paid)s?(?: about)?\s*\$([\d,]+)")
    if pay and int(pay.group(1).replace(",", "")) > EARNINGS_LIMIT:
        return {"status": "fail", "finding": f"Earning ${pay.group(1)} a month, over the ${EARNINGS_LIMIT:,} limit", "evidence": _quote(text, pay)}
    stopped = _find(text, r"(?:not worked|off work|stopped working)\s+(?:since\s+(?:\w+\s+)?20\d\d)")
    years = _find(text, r"(\d+) years")
    # "I am 54 years" style ages are not work history
    history = _find(text, r"(?:worked|drove)[^.]*?(\d+) years") or years
    if stopped and history and int(history.group(1)) >= MIN_WORK_YEARS:
        return {"status": "pass", "finding": f"Out of work, {history.group(1)} years of work history", "evidence": _quote(text, stopped)}
    need = "the month you stopped working" if not stopped else "how many years you worked"
    return {"status": "unknown", "finding": f"We still need {need}", "evidence": _quote(text, history)}


def deadline(text: str, as_of: date) -> dict:
    m = _find(text, r"denial letter dated ([A-Z][a-z]+) (\d{1,2}), (20\d\d)")
    if not m:
        return {"status": "pass", "finding": "No denial letter mentioned: treated as a first application", "evidence": "", "stage": "initial", "due": None, "days_left": None}
    months = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
    try:
        sent = date(int(m.group(3)), months.index(m.group(1).lower()) + 1, int(m.group(2)))
    except ValueError:
        return {"status": "unknown", "finding": "Could not read the denial date", "evidence": _quote(text, m), "stage": "appeal", "due": None, "days_left": None}
    due = sent + timedelta(days=APPEAL_DAYS)
    while due.weekday() >= 5:
        due += timedelta(days=1)
    left = (due - as_of).days
    status = "fail" if left < 0 else "urgent" if left <= 21 else "pass"
    finding = f"Appeal window closed on {due:%B %-d}" if left < 0 else f"Appeal due {due:%B %-d, %Y}: {left} days left"
    return {"status": status, "finding": finding, "evidence": _quote(text, m), "stage": "appeal", "due": due.isoformat(), "days_left": left}


STEPS = {"safety": safety, "medical": medical, "work": work, "deadline": deadline}


def verdict(results: dict) -> tuple[str, str]:
    """Order matters: safety beats everything, a clear no beats a missing fact."""
    if results["safety"]["status"] == "urgent":
        return "call_now", "A person calls today. No automated message is sent."
    for k in ("work", "medical"):
        if results[k]["status"] == "fail":
            return "decline", results[k]["finding"]
    missing = [results[k]["finding"] for k in ("medical", "work") if results[k]["status"] == "unknown"]
    if missing:
        return "need_info", "; ".join([missing[0], *(x[0].lower() + x[1:] for x in missing[1:])])
    return "match", "Meets the screen: send to a lawyer"
