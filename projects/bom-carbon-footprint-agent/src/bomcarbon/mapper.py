"""Deterministic line -> emission-factor mapper with a calibrated-ish confidence."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .factors import FACTORS, Factor

REVIEW_BELOW = 0.60

_TOK = re.compile(r"[a-z0-9][a-z0-9.%/\-+]*")


def tokens(text: str) -> set[str]:
    t = text.lower()
    out = set(_TOK.findall(t))
    out |= {w.strip(".-/+") for w in out}
    return {w for w in out if w}


def _hit(alias: str, toks: set[str], text: str) -> bool:
    if alias in toks:
        return True
    return len(alias) >= 4 and alias in text


@dataclass
class Candidate:
    factor: Factor
    score: float


@dataclass
class Mapping:
    factor_id: str | None
    confidence: float
    candidates: list[Candidate]
    evidence: list[str]
    needs_review: bool


def score_all(text: str) -> list[Candidate]:
    toks = tokens(text)
    low = text.lower()
    out = []
    for f in FACTORS:
        s = sum(w for a, w in f.aliases.items() if _hit(a, toks, low))
        out.append(Candidate(f, s))
    out.sort(key=lambda c: (-c.score, c.factor.id))
    return out


def map_line(text: str) -> Mapping:
    cands = score_all(text)
    top, second = cands[0], cands[1]
    if top.score <= 0:
        return Mapping(None, 0.0, cands, [], True)
    total = top.score + second.score
    conf = round(0.5 * (top.score / (top.score + 3.0)) + 0.5 * ((top.score - second.score) / total) if total else 0.0, 3)
    toks = tokens(text)
    low = text.lower()
    ev = [a for a in top.factor.aliases if _hit(a, toks, low)]
    return Mapping(top.factor.id, conf, cands[:4], ev, conf < REVIEW_BELOW)
