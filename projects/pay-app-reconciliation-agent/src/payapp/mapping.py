"""Map a pay-app line description to a budget cost code.

The scorer is code. When two budget lines score within MARGIN of each other the line is ambiguous:
the model may choose, but only among the candidates the scorer supplies.
"""

import re

from . import llm
from .data import BUDGET, BY_CODE

STOP = {"and", "the", "of", "for", "to", "in", "on", "set", "level", "unit", "units", "work", "a"}
MARGIN = 0.25


def _tok(s: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z0-9]+", s.lower()):
        if w in STOP or len(w) < 2:
            continue
        for suf in ("ing", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[: -len(suf)]
                break
        out.add(w)
    return out


_DOCS = {b.code: _tok(b.name + " " + b.keywords) for b in BUDGET}
_DF = {}
for _t in _DOCS.values():
    for _w in _t:
        _DF[_w] = _DF.get(_w, 0) + 1


def rank(desc: str) -> list[tuple[str, float]]:
    q = _tok(desc)
    scores = []
    for code, doc in _DOCS.items():
        hit = sum(1.0 / _DF[w] for w in q & doc)
        norm = (len(q & doc) / max(len(q), 1)) * 0.5
        scores.append((code, round(hit + norm, 4)))
    scores.sort(key=lambda x: (-x[1], x[0]))
    return scores


def classify(desc: str) -> dict:
    ranked = rank(desc)
    top, second = ranked[0], ranked[1]
    if top[1] <= 0:
        return {"status": "unmapped", "candidates": []}
    if top[1] - second[1] >= MARGIN * top[1]:
        return {"status": "confident", "code": top[0], "candidates": [top[0]]}
    cands = [c for c, s in ranked[:3] if s >= top[1] * 0.4]
    return {"status": "ambiguous", "candidates": cands}


def resolve(desc: str, visitor: str = "") -> dict:
    """Final mapping for one line, with who decided."""
    r = classify(desc)
    if r["status"] == "confident":
        return {"code": r["code"], "by": "rules", "note": "unique best match"}
    if r["status"] == "unmapped":
        return {"code": None, "by": "human", "note": "no budget line matches; needs a person"}
    opts = "\n".join(f"{c}: {BY_CODE[c].name}" for c in r["candidates"])
    try:
        rep = llm.chat(
            "You map construction pay-application line descriptions to budget codes. "
            "Answer with the code only.",
            f"Line: {desc}\nOptions:\n{opts}\nCode:", max_tokens=8, visitor=visitor)
    except llm.Unavailable as e:
        return {"code": r["candidates"][0], "by": "rules-fallback", "flag": True,
                "note": f"model unavailable ({e}); best rule match, flagged for review"}
    got = re.search(r"\d\d \d\d \d\d", rep.text)
    if got and got.group(0) in r["candidates"]:
        return {"code": got.group(0), "by": "model", "note": rep.source}
    return {"code": r["candidates"][0], "by": "rules-fallback", "flag": True,
            "note": f"model answer not one of the options ({rep.source}); best rule match, flagged"}


def resolve_rules(desc: str) -> dict:
    r = classify(desc)
    if r["status"] == "confident":
        return {"code": r["code"], "by": "rules", "note": "unique best match"}
    if r["status"] == "ambiguous":
        return {"code": r["candidates"][0], "by": "rules", "note": "ambiguous; top rule match", "flag": True}
    return {"code": None, "by": "human", "note": "no budget line matches; needs a person"}
