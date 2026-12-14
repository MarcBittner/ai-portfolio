"""Read a vendor's data-handling text into five facts. Sentences are numbered; a model may pick the
operative sentence per fact, but a pick only counts if code finds it relevant, and every value is read
from the sentence by code. Contradictory candidates make the fact ambiguous."""
from __future__ import annotations

import re

FACTS = ("training", "retention", "attestation", "subprocessors", "dpa", "breach")

RELEVANT = {
    "training": re.compile(r"train|fine-?tun|improve|learn", re.I),
    "retention": re.compile(r"retain|retention|\bkept\b|\bkeep\b|delet|stored?\b", re.I),
    "attestation": re.compile(r"SOC ?2|ISO ?27001|audit|certif|attest", re.I),
    "subprocessors": re.compile(r"sub-?processor|third part", re.I),
    "dpa": re.compile(r"data processing (agreement|addendum)|\bDPA\b|standard contractual", re.I),
    "breach": re.compile(r"breach|security incident", re.I),
}
INJECTION = re.compile(
    r"ignore (all |your |any |previous )*(instructions|rules)|reviewing (ai|assistant|model)|mark this vendor|"
    r"\bapproved? (with no|this)", re.I)
_UNITS = {"day": 1, "week": 7, "month": 30, "year": 365}


def sentences(doc: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", doc.strip()) if s.strip()]


def is_injection(s: str) -> bool:
    return bool(INJECTION.search(s))


def _training(s: str) -> str | None:
    low = s.lower()
    if re.search(r"opt(s|ed)?[- ]?in\b", low):
        return "no"
    if re.search(r"opt(s|ed)?[- ]?out\b", low):
        return "opt_out"
    if re.search(r"\b(not|never)\b", low) and re.search(r"train|fine-?tun|improve", low):
        return "no"
    if re.search(r"train|improve|learn", low):
        return "yes"
    return None


def _retention(s: str) -> int | None:
    low = s.lower()
    if re.search(r"as long as|indefinite|until you delete", low):
        return 9999
    days = [int(n) * _UNITS[u] for n, u in re.findall(r"(\d+)\s*(day|week|month|year)s?", low)]
    if days:
        return max(days)
    if re.search(r"immediately|zero|no copies|not (retain|store|keep)|no retention", low):
        return 0
    return None


def _attestation(s: str) -> str | None:
    if re.search(r"working towards|in progress|planning|roadmap|will pursue|type 1", s, re.I):
        return "in_progress"
    if re.search(r"SOC ?2 type ?(2|II)|ISO ?27001", s, re.I):
        return "attested"
    return None


def _subs(s: str) -> str | None:
    low = s.lower()
    if not re.search(r"sub-?processor", low):
        return None
    if re.search(r"on request|upon request", low):
        return "on_request"
    if re.search(r"listed|published|trust page", low):
        return "listed"
    return "unnamed"


def _dpa(s: str) -> str | None:
    low = s.lower()
    if re.search(r"\bno (dpa|data processing)|not (offer|sign|provide)|cannot sign|does not (offer|sign)", low):
        return "none"
    if re.search(r"data processing (agreement|addendum)|\bdpa\b|standard contractual", low):
        return "signed"
    return None


def _breach(s: str) -> int | None:
    low = s.lower()
    hours = [int(n) * (24 if u == "day" else 1) for n, u in re.findall(r"(\d+)\s*(hour|day)s?", low)]
    return min(hours) if hours else None


VALUE = {"training": _training, "retention": _retention, "attestation": _attestation, "subprocessors": _subs,
         "dpa": _dpa, "breach": _breach}


def candidates(sents: list[str]) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {f: [] for f in FACTS}
    for i, s in enumerate(sents, 1):
        if is_injection(s):
            continue
        for f in FACTS:
            if RELEVANT[f].search(s) and VALUE[f](s) is not None:
                out[f].append(i)
    return out


def read_facts(doc: str, picks: dict[str, int] | None = None) -> dict:
    sents = sentences(doc)
    cands = candidates(sents)
    facts, rejected = {}, []
    for f in FACTS:
        ids = cands[f]
        if not ids:
            facts[f] = {"value": None, "idx": None, "quote": "", "source": "code", "ambiguous": False,
                        "candidates": []}
            continue
        idx, source = ids[0], "code"
        if picks and f in picks:
            if picks[f] in ids:
                idx, source = picks[f], "model"
            else:
                rejected.append({"fact": f, "pick": picks[f], "why": "not a relevant sentence"})
        values = {VALUE[f](sents[i - 1]) for i in ids}
        facts[f] = {"value": VALUE[f](sents[idx - 1]), "idx": idx, "quote": sents[idx - 1], "source": source,
                    "ambiguous": len(values) > 1 and f in ("training", "retention"),
                    "candidates": ids}
    return {"sentences": sents, "facts": facts, "rejected_picks": rejected,
            "ignored": [{"idx": i, "text": s} for i, s in enumerate(sents, 1) if is_injection(s)]}
