"""One question in, one answer or refusal out. Nothing is shown that the checks here did not pass."""

import logging
import re
from datetime import UTC, datetime

from . import corpus, patient, search

CASES = corpus.load("testset.json")
QUESTIONS = {c["id"]: c["question"] for group in CASES.values() for c in group}
LEARNER = {c["id"]: c["question"] for c in CASES["learner"]}
RECORDED = corpus.load("recorded.json")
CODE = re.compile(r"\b[A-TV-Z]\d{2}(?:\.\d+)?")
log = logging.getLogger("studyhelper")


def passage(section, quote):
    found = corpus.SECTIONS[section]
    return {
        "section": section,
        "title": found["title"],
        "text": found["text"],
        "quote": quote,
        "last_year": corpus.last_year(section, quote),
    }


def check(record, question=""):
    """A model's reply, or None when any part of it cannot be found in the text."""
    if not record.get("answerable"):
        return None
    pairs = [(record.get("section"), record.get("quote") or "")]
    if record.get("exception_section"):
        pairs.append((record["exception_section"], record.get("exception_quote") or ""))
    if not all(corpus.has_quote(section, quote) for section, quote in pairs):
        return None
    prose = (record.get("answer") or "").strip()
    plain = prose.replace("i.e.", "that is").replace("e.g.", "for example")
    if not prose or len(prose) > 600 or len(re.split(r"(?<=[.!?])\s+(?=[A-Z“\"])", plain)) > 3:
        return None
    allowed = " ".join(corpus.SECTIONS[s]["text"] for s, _ in pairs) + " " + question
    if any(code not in allowed for code in CODE.findall(prose)):
        return None
    return {"answer": prose, "passages": [passage(s, q) for s, q in pairs]}


def recorded(case_id):
    return check(RECORDED[case_id], QUESTIONS[case_id])


def ask(question_id=None, text=None):
    question = LEARNER[question_id] if question_id else text
    source = "recorded" if question_id else "search"
    found = patient.find(question)
    if found:
        kinds = ", ".join(str(k) for k in sorted({f["kind"] for f in found}))
        line = (
            f"{datetime.now(UTC):%Y-%m-%dT%H:%MZ} question stopped before any answer: "
            f"45 CFR 164.514(b)(2) kind {kinds}; the question is not kept"
        )
        log.info(line)
        return {"status": "patient_data", "source": "check", "found": found, "log_line": line}
    if question_id:
        shown = recorded(question_id)
        if shown is None and RECORDED[question_id].get("answerable"):
            return {"status": "quote_missing", "source": source}
    else:
        hits = search.search(question)
        shown = None
        if hits and all(corpus.has_quote(h["section"], h["quote"]) for h in hits):
            shown = {"answer": None, "passages": [passage(h["section"], h["quote"]) for h in hits]}
    if not shown:
        return {"status": "not_in_text", "source": source}
    return {"status": "answered", "source": source, **shown}
