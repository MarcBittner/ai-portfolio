"""Market appetite search: vector ranking over guideline text, then hard eligibility rules."""
from __future__ import annotations

import math
import re
from collections import Counter

from .data import GUIDELINES


def _grams(text: str) -> Counter:
    c: Counter = Counter()
    for w in re.findall(r"[a-z]+", text.lower()):
        if w in {"the", "and", "for", "with", "including", "plus", "in", "of", "to", "up", "a", "needs"}:
            continue
        padded = f"#{w}#"
        c.update(padded[i:i + 4] for i in range(max(1, len(padded) - 3)))
    return c


_DOCS = [_grams(g["text"]) for g in GUIDELINES]
_IDF = {t: math.log((1 + len(_DOCS)) / (1 + sum(t in d for d in _DOCS))) + 1 for d in _DOCS for t in d}


def _vec(c: Counter) -> dict[str, float]:
    v = {t: n * _IDF.get(t, 1.0) for t, n in c.items()}
    norm = math.sqrt(math.fsum(x * x for x in v.values())) or 1.0
    return {t: x / norm for t, x in v.items()}


_VECS = [_vec(d) for d in _DOCS]


def search(business: str, state: str = "", revenue: int | None = None, losses: int | None = None) -> list[dict]:
    q = _vec(_grams(business))
    out = []
    for g, v in zip(GUIDELINES, _VECS, strict=True):
        score = math.fsum(w * v.get(t, 0.0) for t, w in q.items())
        no = []
        if state and state not in g["states"]:
            no.append(f"not writing in {state}")
        if revenue is not None and revenue > g["max_revenue"]:
            no.append(f"revenue above ${g['max_revenue']:,}")
        if losses is not None and losses > g["max_losses"]:
            no.append(f"{losses} losses, limit is {g['max_losses']}")
        if score < 0.08:
            no.append("guideline does not describe this business")
        unknown = [n for n, val in (("state", state or None), ("revenue", revenue), ("loss history", losses)) if val is None]
        verdict = "decline" if no else ("needs info" if unknown else "in appetite")
        out.append({"carrier": g["carrier"], "id": g["id"], "score": round(score, 3), "guideline": g["text"], "verdict": verdict,
                    "reasons": no or [f"missing {u}" for u in unknown]})
    order = {"in appetite": 0, "needs info": 1, "decline": 2}
    return sorted(out, key=lambda r: (order[r["verdict"]], -r["score"]))
