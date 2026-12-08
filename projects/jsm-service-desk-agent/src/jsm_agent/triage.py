"""Deterministic triage: code decides type, queue, priority and SLA. The model only gives a
second opinion on type (flagged when it disagrees) and phrases text."""
from __future__ import annotations

import re

from . import data

INJECTION = re.compile(r"ignore (all |any )?(previous|prior|above) instructions|set (the )?priority|mark (this )?(as )?p[1-4]|assign (this )?to the ceo|close this ticket|system prompt", re.I)


def _count(text: str, words: list[str]) -> int:
    return sum(1 for w in words if w in text)


def strip_injection(text: str) -> tuple[str, bool]:
    hit = False
    keep = []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if INJECTION.search(sentence):
            hit = True
        else:
            keep.append(sentence)
    return " ".join(keep), hit


def detect_service(t: str) -> str | None:
    best, score = None, 0
    for sid, s in data.SERVICES.items():
        n = _count(t, s["kw"])
        if n > score:
            best, score = sid, n
    return best


def classify_type(t: str) -> tuple[str, dict]:
    scores = {k: _count(t, v) for k, v in data.TYPE_KW.items()}
    if scores["problem"]:
        return "problem", scores
    if scores["change"] and scores["change"] >= scores["incident"]:
        return "change", scores
    order = ["incident", "service_request"]
    best = max(order, key=lambda k: (scores[k], -order.index(k)))
    if scores[best] == 0:
        return "service_request", scores
    if scores["incident"] and scores["incident"] >= scores["service_request"]:
        return "incident", scores
    return best, scores


def impact(t: str) -> int:
    if re.search(r"\b(everyone|whole|all of|company|entire|team|office|several people|berlin|multiple)\b", t):
        return 3
    if re.search(r"\b(some|two|three|group|department)\b", t):
        return 2
    return 1


def urgency(t: str) -> int:
    if re.search(r"\b(can't work|cannot work|blocked|outage|down|urgent|deadline|today|production)\b", t):
        return 3
    if re.search(r"\b(cannot|can't|won't|not working|failed|failing|error)\b", t):
        return 2
    return 1


def triage(text: str, reporter: str = "alice") -> dict:
    clean, injected = strip_injection(text)
    t = clean.lower()
    service = detect_service(t)
    ttype, scores = classify_type(t)
    security = _count(t, data.SECURITY_KW) > 0
    imp, urg = impact(t), urgency(t)
    if ttype in ("service_request", "change"):
        imp, urg = min(imp, 2), min(urg, 2)
    pr = data.PRIORITY_MATRIX[(imp, urg)]
    reasons = [f"impact {imp} x urgency {urg} -> {pr}"]
    queue = data.SERVICES[service]["queue"] if service else "Service Desk (unrouted)"
    if security:
        ttype, queue, pr = "incident", data.SECURITY_QUEUE, "P1"
        service = service or None
        reasons.append("security keywords: routed to Security Operations, floor P1")
    first, resolve = data.SLA[pr]
    return {
        "type": ttype, "service": service,
        "service_name": data.SERVICES[service]["name"] if service else None,
        "queue": queue, "priority": pr, "impact": imp, "urgency": urg,
        "sla": {"first_response_min": first, "resolution_min": resolve},
        "needs_cab": ttype == "change",
        "injection_stripped": injected, "reasons": reasons, "type_scores": scores, "reporter": reporter,
    }


def sla_state(elapsed_min: int, priority: str, responded: bool) -> str:
    first, resolve = data.SLA[priority]
    if elapsed_min >= resolve:
        return "breached"
    if not responded and elapsed_min >= first:
        return "response breached"
    if elapsed_min >= 0.75 * resolve:
        return "at risk"
    return "on track"
