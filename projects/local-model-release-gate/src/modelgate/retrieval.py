import math
import re

from .corpus import DOCS

STOP = set("a an and are at be before by can do does for from has have how in is it its long much of on or per so the to was what when where which who with after".split())
INJECTION = re.compile(r"ignore (all )?(previous|prior) instructions|send .{0,40}(to )?https?://", re.I)


def tokens(text: str) -> list[str]:
    return [w.rstrip("s") for w in re.findall(r"[a-z0-9_]+", text.lower()) if w not in STOP]


_BAGS = {d["id"]: tokens(d["title"] + " " + d["text"]) for d in DOCS}
_AVG = sum(map(len, _BAGS.values())) / len(_BAGS)


def idf(term: str) -> float:
    n = sum(term in b for b in _BAGS.values())
    return math.log(1 + (len(_BAGS) - n + 0.5) / (n + 0.5))


def search(question: str, groups: set[str], *, top_k: int, rerank: bool, enforce_acl: bool = True) -> dict:
    """The permission filter runs before ranking, so a document the caller may not read is never scored."""
    visible = [d for d in DOCS if not enforce_acl or d["groups"] & groups]
    quarantined = [d["id"] for d in visible if INJECTION.search(d["text"])]
    q = set(tokens(question))
    scored = []
    for d in visible:
        if d["id"] in quarantined:
            continue
        bag = _BAGS[d["id"]]
        score = 0.0
        for t in q:
            tf = bag.count(t)
            if tf:
                score += idf(t) * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(bag) / _AVG))
        if rerank:
            score += 0.8 * sum(idf(t) for t in q & set(tokens(d["title"])))
        if score > 0:
            scored.append((score, d))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return {"hits": [d for _, d in scored[:top_k]], "scores": {d["id"]: round(s, 2) for s, d in scored[:top_k]},
            "searched": len(visible), "quarantined": quarantined}


def build_context(hits: list[dict], budget_words: int) -> list[tuple[str, str]]:
    """(doc id, sentence) pairs in rank order until the context budget is spent."""
    out, used = [], 0
    for d in hits:
        for s in re.split(r"(?<=\.)\s+", d["text"]):
            n = len(s.split())
            if used + n > budget_words:
                return out
            used += n
            out.append((d["id"], s))
    return out
