"""Requirement -> proof mapping. A requirement with no fact above the threshold is recorded as a gap."""
import math
import re
from dataclasses import dataclass

from appwriter.facts import FACTS, Fact
from appwriter.textutil import tokens

THRESHOLD = 0.34
_DOCS = {f.id: set(tokens(f.text + " " + f.tags)) for f in FACTS}
_DF: dict[str, int] = {}
for _d in _DOCS.values():
    for _t in _d:
        _DF[_t] = _DF.get(_t, 0) + 1


def _idf(t: str) -> float:
    return math.log(1 + len(FACTS) / (1 + _DF.get(t, 0)))


@dataclass
class Match:
    requirement: str
    fact: Fact | None
    score: float
    alternatives: list[str]


def split_requirements(posting: str, limit: int = 10) -> list[str]:
    reqs = []
    for line in posting.splitlines():
        line = line.strip()
        if re.match(r"^[*\-•]\s+", line):
            reqs.append(re.sub(r"^[*\-•]\s+", "", line)[:200])
    if not reqs:
        reqs = [s.strip()[:200] for s in re.split(r"[.\n]", posting) if len(s.split()) >= 4]
    return reqs[:limit]


def score(req_tokens: list[str], fact_id: str) -> float:
    rt = set(req_tokens)
    if not rt:
        return 0.0
    total = sum(_idf(t) for t in rt)
    hit = sum(_idf(t) for t in rt if t in _DOCS[fact_id])
    return hit / total


def map_requirement(req: str, taken: set[str] | None = None) -> Match:
    rt = tokens(req)
    ranked = sorted(((score(rt, f.id), f) for f in FACTS), key=lambda x: -x[0])
    best_s, best = ranked[0]
    alts = [f.id for s, f in ranked[1:3] if s >= THRESHOLD]
    if best_s < THRESHOLD:
        return Match(req, None, round(best_s, 3), [])
    return Match(req, best, round(best_s, 3), alts)


def map_posting(posting: str) -> list[Match]:
    return [map_requirement(r) for r in split_requirements(posting)]
