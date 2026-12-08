from __future__ import annotations

import math
import re
from collections import Counter

from . import data

STOP = set(
    "the a an to of and or in on is it for my i me we you with this that how do can not be at from are was have has".split()  # noqa: SIM905
)


def _tok(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 1]


_DOCS = [(a, Counter(_tok(a["title"] + " " + a["title"] + " " + a["body"]))) for a in data.KB]
_DF = Counter(w for _, c in _DOCS for w in c)


def search(text: str, service: str | None = None, k: int = 2) -> list[dict]:
    q = set(_tok(text))
    out = []
    for art, c in _DOCS:
        score = sum(math.log(1 + len(_DOCS) / _DF[w]) * (1 + math.log(c[w])) for w in q if w in c)
        if service and art["service"] == service:
            score *= 1.5
        if score > 0:
            out.append({"id": art["id"], "title": art["title"], "score": round(score, 2), "body": art["body"], "service": art["service"]})
    return sorted(out, key=lambda r: -r["score"])[:k]


def deflection(text: str, service: str | None, ttype: str, threshold: float = 4.0) -> dict | None:
    if ttype not in ("service_request", "incident"):
        return None
    hits = search(text, service)
    if hits and hits[0]["score"] >= threshold and (service is None or hits[0]["service"] == service):
        return hits[0]
    return None
