import math
import re
from collections import Counter

from refdeploy.data import DOCS, ROLES

STOP = set(
    (
        "a an the of to in on for is are be do does can i my me you your it and or with at by "
        "from what how when who this that if any there will after before good please many big give certain amount long something item arrived have get"
    ).split()
)
WORD = re.compile(r"[a-z0-9$%]+")


def _stem(w: str) -> str:
    if w == "kept":
        return "keep"
    for suf in ("ing", "ed", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf) and not w.endswith("ss"):
            w = w[:-len(suf)]
            break
    return w[:-1] if w.endswith("e") and len(w) > 4 else w


def tokens(text: str) -> list[str]:
    out = []
    for w in WORD.findall(text.lower()):
        if w in STOP:
            continue
        out.append(_stem(w))
    return out


_TOK = {d["id"]: tokens(d["title"] + " " + d["text"]) for d in DOCS}
_DF = Counter(t for ts in _TOK.values() for t in set(ts))
_AVG = sum(len(v) for v in _TOK.values()) / len(_TOK)
MIN_SCORE = 2.2
MIN_TERMS = 1
MIN_COVERAGE = 0.45


def _idf(t: str) -> float:
    return math.log(1 + (len(DOCS) - _DF.get(t, 0) + 0.5) / (_DF.get(t, 0) + 0.5))


def _coverage(q: list[str], did: str) -> float:
    have = set(_TOK[did])
    total = sum(_idf(t) for t in set(q))
    return sum(_idf(t) for t in set(q) if t in have) / total if total else 0.0


def _bm25(q: list[str], did: str) -> tuple[float, int]:
    tf = Counter(_TOK[did])
    n, s, hit = len(DOCS), 0.0, 0
    for t in set(q):
        if t not in tf:
            continue
        hit += 1
        idf = math.log(1 + (n - _DF[t] + 0.5) / (_DF[t] + 0.5))
        s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(_TOK[did]) / _AVG))
    return s, hit


def search(query: str, role: str, acl_filter: bool = True, k: int = 3) -> list[dict]:
    allowed = ROLES[role]
    q = tokens(query)
    ranked = []
    for d in DOCS:
        if acl_filter and d["acl"] not in allowed:
            continue
        s, hit = _bm25(q, d["id"])
        if hit >= MIN_TERMS and s >= MIN_SCORE and _coverage(q, d["id"]) >= MIN_COVERAGE:
            ranked.append({"id": d["id"], "title": d["title"], "acl": d["acl"], "text": d["text"], "score": round(s, 2)})
    ranked.sort(key=lambda r: -r["score"])
    return ranked[:k]


def best_sentences(query: str, docs: list[dict], n: int = 2) -> str:
    q = set(tokens(query))
    cands = []
    for rank, d in enumerate(docs[:2]):
        for sent in re.split(r"(?<=[.])\s+", d["text"]):
            ov = len(q & set(tokens(sent)))
            if ov:
                cands.append((ov, -rank, sent, d["id"]))
    cands.sort(key=lambda c: (-c[0], -c[1]))
    top = cands[:n]
    return " ".join(f"{s} [{i}]" for _, _, s, i in top)
