"""Test cases and clarification questions derived from each story and criterion by plain rules."""

from __future__ import annotations

import re

from .criteria import StoryCheck

RETRY = re.compile(r"\b(up to \d+|at most|times|retry|retries|retried)\b", re.I)
TIME = re.compile(r"\b(day|days|hour|hours|within|after|before|milliseconds|seconds|minutes)\b", re.I)
AMOUNT = re.compile(r"\b(percent|%|amount|total|price|quantity|count)\b", re.I)
LISTING = re.compile(r"\b(list|report|export|page|download)\b", re.I)
PERM = re.compile(r"\b(admin|owner|role|permission|denied|only|unauthori[sz]ed|forbidden|agent|publisher)\b", re.I)
DATA = re.compile(r"\b(ledger|audit|record|recorded|stored|exactly once|total|line items|attribution|timestamp|database)\b", re.I)


def _edge_case(text: str) -> str:
    if RETRY.search(text):
        return "Boundary: stop at the stated limit and do not repeat the action after it"
    if TIME.search(text):
        return "Boundary: exactly at the stated time and just inside and outside it"
    if AMOUNT.search(text):
        return "Boundary: zero, the maximum allowed and one over the limit"
    if LISTING.search(text):
        return "Boundary: empty result and a very large result"
    return "Edge: empty or missing input and a duplicate submission"


def _negative_case(text: str) -> str:
    if PERM.search(text):
        return "Negative: a caller without permission is denied and the action is not performed"
    return "Negative: invalid input or a failing dependency is rejected with a clear error and no partial change"


def cases_for_criterion(sid: str, index: int, check) -> list[dict]:
    cid = f"{sid}-C{index}"
    if not check.measurable:
        first = ", ".join(check.vague_terms[:2])
        return [{"kind": "clarify", "criterion": cid,
                 "text": f"Not testable as written ({first}): ask Product for a measurable threshold before designing tests"}]
    out = [
        {"kind": "happy_path", "criterion": cid, "text": f"Happy path: {check.text}"},
        {"kind": "edge_case", "criterion": cid, "text": _edge_case(check.text)},
        {"kind": "negative_path", "criterion": cid, "text": _negative_case(check.text)},
    ]
    if DATA.search(check.text):
        out.append({"kind": "data_check", "criterion": cid,
                    "text": f"Data check: the result of '{check.text[:80]}' is stored once and matches the source record"})
    return out


GAP_DETAIL = {
    "edge cases": ("What are the limits and boundary cases", "Product"),
    "negative path": ("What should happen on invalid input or a failing dependency (status, message, retry)", "Engineering"),
    "permission check": ("Who is allowed to perform this, and what happens to a caller without permission", "Product"),
    "data validation": ("Which records must be written or updated, and how do we verify exactly-once behavior", "Engineering"),
}


def questions_for_story(story_title: str, check: StoryCheck) -> list[dict]:
    qs: list[dict] = []

    def add(owner: str, question: str, about: str) -> None:
        qn = re.sub(r"[^a-z0-9]+", " ", question.lower()).strip()
        if any(re.sub(r"[^a-z0-9]+", " ", q["question"].lower()).strip() == qn for q in qs):
            return
        qs.append({"id": f"{check.sid}-Q{len(qs) + 1}", "owner": owner, "question": question, "about": about})

    if not check.criteria:
        add("Product", f"What outcome should '{story_title}' produce, and what does done look like for the customer?", "missing criteria")
        add("Engineering", f"Which API, database or third-party systems does '{story_title}' change, and what error states can they return?",
            "missing criteria")
    for i, c in enumerate(check.criteria, 1):
        if not c.measurable:
            terms = " / ".join(c.vague_terms[:3])
            add("Product", f"What measurable threshold defines '{c.text}' ({terms}), for example a time, a count or a percentage?",
                f"vague criterion {check.sid}-C{i}")
    for gap in check.gaps:
        if gap == "happy path":
            continue
        if gap == "permission check":
            add("Product", f"Who is allowed to perform '{story_title}', and what should happen for a caller without permission?",
                "permission check")
        elif gap == "data validation":
            add("Engineering", f"What records must '{story_title}' write or update, and how do we verify exactly-once behavior?",
                "data validation")
        else:
            detail, owner = GAP_DETAIL[gap]
            add(owner, f"{detail} for '{story_title}'?", gap)
    return qs
