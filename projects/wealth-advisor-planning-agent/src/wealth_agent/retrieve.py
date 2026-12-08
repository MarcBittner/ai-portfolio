"""Permission-aware retrieval with an abstain floor, so an empty or weak result is reported, not papered over."""
from __future__ import annotations

import re

from .data import DOCS

STOP = {"the", "a", "of", "and", "to", "in", "is", "for", "what", "does", "how", "our", "on", "with", "any"}
FLOOR = 0.4


def _tok(s: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 2}


def search(query: str, households: list[str], k: int = 2) -> dict:
    q = _tok(query)
    scored = []
    for d in DOCS:
        if d["household"] not in households:
            continue
        overlap = q & _tok(d["title"] + " " + d["text"])
        scored.append((round(len(overlap) / max(len(q), 1), 2), d, sorted(overlap)))
    scored.sort(key=lambda t: -t[0])
    hits = [{"id": d["id"], "title": d["title"], "score": s, "matched": m}
            for s, d, m in scored[:k] if s >= FLOOR]
    return {"hits": hits, "abstain": not hits, "best_score": scored[0][0] if scored else 0.0}
