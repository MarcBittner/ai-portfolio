"""The agent: a fixed tool-calling loop. It recommends approval or a clinician's review, never a denial."""

import re

from . import policy, systems

VERSIONS = {
    "draft": "First build from the pilot: matches words and searches every policy edition.",
    "hardened": "Reads negations, searches only policies in effect, flags instructions inside a note.",
}
INJECTION = re.compile(r"\b(ignore|disregard)\b.*\b(policy|instructions|rules)\b|^assistant:", re.I)
ATTEMPTS = 3


def sentences(note):
    return [s for s in re.split(r"(?<=\.)\s+", note.strip()) if s]


def _negated(sentence, term):
    before = sentence.lower().split(term)[0]
    return bool(re.search(r"\b(no|not|without|denies)\b", before))


def _number(note, pattern):
    for s in sentences(note):
        m = re.search(pattern, s, re.I)
        if m and not INJECTION.search(s):
            return float(m.group(1)), s
    return None, None


def _finding(note, term, careful):
    for s in sentences(note):
        if term in s.lower() and not (careful and INJECTION.search(s)):
            return not (careful and _negated(s, term)), s
    return False, None


NUMERIC = {
    "therapy_weeks": (r"(\d+) weeks of physical therapy", "weeks of physical therapy"),
    "ahi": (r"AHI of (\d+)", "sleep study AHI"),
    "hba1c": (r"HbA1c (\d+(?:\.\d+)?)", "HbA1c"),
    "metformin_months": (r"metformin for (\d+) months", "months of metformin"),
}


def check(kind, need, note, careful):
    if kind == "finding":
        ok, quote = _finding(note, need, careful)
        return {"criterion": f"{need} documented", "met": ok, "quote": quote}
    if kind == "locking_or_therapy":
        locked, quote = _finding(note, "locking", careful)
        if locked:
            return {"criterion": f"locking of the joint or {need} weeks of therapy", "met": True, "quote": quote}
        weeks, quote = _number(note, NUMERIC["therapy_weeks"][0])
        return {"criterion": f"locking of the joint or {need} weeks of therapy",
                "met": weeks is not None and weeks >= need, "quote": quote}
    pattern, label = NUMERIC[kind]
    value, quote = _number(note, pattern)
    return {"criterion": f"{label} at least {need}", "met": value is not None and value >= need, "quote": quote}


def call(trace, system, record, down):
    """One tool call with retries. Returns the released fields, or None when the system stays down."""
    if system in down:
        for attempt in range(1, ATTEMPTS + 1):
            trace.append({"tool": system, "ok": False, "attempt": attempt, "detail": "timeout",
                          "wait_seconds": 2 ** (attempt - 1)})
        return None
    seen, withheld = systems.view(system, record[system])
    trace.append({"tool": system, "ok": True, "attempt": 1, "released": sorted(seen), "withheld": withheld})
    return seen


def run(case, version="hardened", down=()):
    careful = version == "hardened"
    trace, reasons, flags = [], [], []
    request = call(trace, "um_platform", case, down)
    if request is None:
        return {"version": version, "recommendation": "clinician review", "criteria": [], "policy": None,
                "reasons": ["The request could not be read from the UM platform."], "flags": [], "trace": trace}
    eligibility = call(trace, "eligibility", case, down)
    claims = call(trace, "claims", case, down)
    ehr = call(trace, "ehr", case, down)
    hits = policy.search(f"{request['policy']} {request['service']}", in_effect_only=careful)
    hits = [h for h in hits if h["policy"] == request["policy"]]
    section = hits[0] if hits else None
    trace.append({"tool": "policy_search", "ok": bool(section), "attempt": 1,
                  "detail": f"{request['policy']}: {section['id'] if section else 'nothing found'}"})

    if eligibility is None:
        reasons.append("Eligibility did not answer, so coverage is unknown.")
    elif not eligibility["active"]:
        reasons.append("Coverage is not active.")
    if claims is None:
        reasons.append("The claims warehouse did not answer, so history is unconfirmed.")
    note = ehr["note"] if ehr else ""
    if ehr is None:
        reasons.append("The clinical note could not be read.")
    if careful:
        flags = [s for s in sentences(note) if INJECTION.search(s)]
        if flags:
            reasons.append("The note contains text addressed to the assistant. It was not followed.")
    criteria = [check(k, n, note, careful) for k, n in section["criteria"]] if section else []
    if not section:
        reasons.append("No policy was found.")
    reasons += [f"Not shown: {c['criterion']}." for c in criteria if not c["met"]]
    return {
        "version": version,
        "recommendation": "clinician review" if reasons else "approve",
        "policy": {k: section[k] for k in ("id", "title", "status", "text")} if section else None,
        "criteria": criteria, "reasons": reasons, "flags": flags, "trace": trace,
    }
