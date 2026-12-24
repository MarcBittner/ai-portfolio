import hashlib
import math
import re
from collections import Counter

from .data import RESPONSES

STOP = set(re.findall(r"[a-z]+", (
    "a an and any are as at be been but by did do for from had has have how i in is it its my of on or so "
    "than that the their them then there they this to was we went were what when where which who why with "
    "you people anyone participant participants shopper shoppers study anything "
)))
SYNONYMS = {"pay": ["payment", "card", "paying"], "price": ["total", "fee", "fees"], "distrust": ["trick", "trust"],
            "substitutions": ["swap", "swaps"], "time": ["slot", "window"], "typed": ["form", "cleared"],
            "visible": ["hidden", "saw"], "finding": ["search", "found"], "read": ["faint", "text"],
            "allergies": ["allergy"], "contacted": ["email", "call"], "love": ["felt", "trick", "gave"]}
DIM = 512


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def embed(text: str) -> dict[int, float]:
    grams = Counter()
    for w in words(text):
        pad = f"#{w}#"
        for i in range(len(pad) - 2):
            grams[int(hashlib.md5(pad[i:i + 3].encode()).hexdigest()[:8], 16) % DIM] += 1
    norm = math.sqrt(sum(v * v for v in grams.values())) or 1
    return {k: v / norm for k, v in grams.items()}


_DOCS = [words(r["topic"] + " " + r["text"]) for r in RESPONSES]
_VECS = [embed(r["topic"] + " " + r["text"]) for r in RESPONSES]
_DF = Counter(w for d in _DOCS for w in set(d))
_AVG = sum(map(len, _DOCS)) / len(_DOCS)


def bm25(query: list[str], doc: list[str]) -> float:
    tf, score = Counter(doc), 0.0
    for w in set(query):
        if tf[w]:
            idf = math.log(1 + (len(_DOCS) - _DF[w] + 0.5) / (_DF[w] + 0.5))
            score += idf * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * len(doc) / _AVG))
    return score


def search(question: str, mode: str = "hybrid", k: int = 4) -> list[dict]:
    q = words(question)
    if mode == "hybrid":
        q = q + [s for w in q for s in SYNONYMS.get(w, [])]
    qv = embed(" ".join(q))
    scored = []
    for r, d, v in zip(RESPONSES, _DOCS, _VECS):
        lexical = bm25(q, d)
        if mode == "hybrid":
            vector = sum(x * v.get(i, 0) for i, x in qv.items())
            score = lexical + 4 * vector
            keep = lexical > 0 or vector >= 0.22
        else:
            score, keep = lexical, lexical > 0
        if keep:
            scored.append((score, r))
    scored.sort(key=lambda s: (-s[0], s[1]["id"]))
    top = k if mode == "keyword" else k + 1
    return [{**r, "score": round(s, 2)} for s, r in scored[:top]]
