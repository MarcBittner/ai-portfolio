"""Four simulated retrieval backends behind one interface: search(backend, query, config) -> ranked hits.

The backends are deterministic stand-ins for real search APIs; a live adapter only has to return the same hit shape.
"""
from __future__ import annotations

import hashlib
import math
import re
from datetime import date
from typing import Any

from .data import AS_OF, BACKENDS, CORPUS

STOP = {
    "a", "an", "the", "of", "to", "in", "on", "for", "and", "or", "is", "are", "was", "were", "be",
    "do", "does", "did", "how", "what", "which", "who", "when", "why", "this", "that", "it", "its",
    "by", "with", "at", "from", "as", "has", "have", "had", "not", "no", "we", "our", "you", "your",
    "i", "my", "me", "can", "will", "new",
}

CONCEPTS = [
    {"fund", "funding", "raise", "raised", "round", "series", "seed", "secure", "secured", "money", "invest"},
    {"retry", "retried", "resend", "replay", "redeliver", "redelivery", "rejected", "failed"},
    {"limit", "throttle", "429", "requests", "rate"},
    {"page", "pagination", "cursor", "cursors", "paging", "next_cursor", "list"},
    {"duplicate", "twice", "idempotency", "idempotent", "repeat", "charge", "charges"},
    {"cto", "technology", "technical"},
    {"hire", "hiring", "roles", "open", "engineers", "recruit"},
    {"ship", "shipped", "launch", "launches", "launched", "released", "release", "product"},
    {"deadline", "within", "hours", "report", "reporting"},
    {"fine", "fined", "penalty", "penalties", "enforcement", "notice", "notices"},
    {"capital", "requirement", "requirements", "minimum"},
    {"outsource", "outsourcing", "cloud", "exit", "provider", "providers"},
    {"signing", "secret", "signature", "hmac", "rotate", "rotation", "rotated"},
]
CONCEPT_OF: dict[str, list[str]] = {}
for _i, _g in enumerate(CONCEPTS):
    for _w in _g:
        CONCEPT_OF.setdefault(_w, []).append(f"~c{_i}")


def stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def concepts(text: str) -> list[str]:
    out: list[str] = []
    for w in re.findall(r"[a-z0-9_$%]+", text.lower()):
        out += CONCEPT_OF.get(w, []) + CONCEPT_OF.get(stem(w), [])
    return out


def tokens(text: str, expand: bool = False) -> list[str]:
    out: list[str] = []
    for w in re.findall(r"[a-z0-9_$%]+", text.lower()):
        if w in STOP:
            continue
        s = stem(w)
        out.append(s)
        if expand:
            out += CONCEPT_OF.get(w, []) + CONCEPT_OF.get(s, [])
    return out


class _Index:
    def __init__(self, docs: list[list[str]]):
        self.docs = docs
        self.n = len(docs)
        self.avg = sum(len(d) for d in docs) / max(self.n, 1)
        self.df: dict[str, int] = {}
        for d in docs:
            for t in set(d):
                self.df[t] = self.df.get(t, 0) + 1

    def score(self, query: list[str], i: int) -> float:
        d = self.docs[i]
        s = 0.0
        for t in set(query):
            tf = d.count(t)
            if not tf:
                continue
            idf = math.log(1 + (self.n - self.df[t] + 0.5) / (self.df[t] + 0.5))
            s += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(d) / self.avg))
        return s


def _full(d: dict[str, Any]) -> str:
    return d["title"] + " " + d["title"] + " " + d["text"]


_IDX = {
    "keyword": _Index([tokens(_full(d)) for d in CORPUS]),
    "semantic": _Index([tokens(_full(d)) for d in CORPUS]),
    "concepts": _Index([concepts(_full(d)) for d in CORPUS]),
    "serp_proxy": _Index([tokens(d["title"]) for d in CORPUS]),
}


def _age_days(published: str) -> int:
    return (date.fromisoformat(AS_OF) - date.fromisoformat(published)).days


def _rank(backend: str, query: str) -> list[tuple[int, float]]:
    n = len(CORPUS)
    if backend == "keyword":
        q = tokens(query)
        sc = [_IDX["keyword"].score(q, i) for i in range(n)]
    elif backend == "semantic":
        q, c = tokens(query), concepts(query)
        sc = [_IDX["semantic"].score(q, i) + 2 * _IDX["concepts"].score(c, i) for i in range(n)]
    elif backend == "serp_proxy":
        q = tokens(query)
        sc = [_IDX["serp_proxy"].score(q, i) * (0.5 + CORPUS[i]["pop"]) for i in range(n)]
    else:
        kw = _rank("keyword", query)
        sm = _rank("semantic", query)
        fused: dict[int, float] = {}
        for ranked in (kw, sm):
            for pos, (i, _) in enumerate(ranked):
                fused[i] = fused.get(i, 0.0) + 1 / (10 + pos)
        sc = [fused.get(i, 0.0) / (1 + _age_days(CORPUS[i]["published"]) / 150) for i in range(n)]
    order = sorted(range(n), key=lambda i: (-sc[i], CORPUS[i]["id"]))
    return [(i, sc[i]) for i in order if sc[i] > 0]


def _jitter(backend: str, query: str) -> float:
    h = int(hashlib.md5(f"{backend}|{query}".encode()).hexdigest()[:6], 16) / 0xFFFFFF
    return 0.8 + 0.9 * h


def latency_ms(backend: str, query: str) -> int:
    return round(BACKENDS[backend]["p50"] * _jitter(backend, query))


def snippet(d: dict[str, Any], backend: str) -> str:
    return d["text"].split(". ")[0].rstrip(".") + "." if backend == "serp_proxy" else d["text"]


def search(backend: str, query: str, config: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    cfg = {"num_results": 5, "include_domains": [], "start_published_date": None, **(config or {})}
    allowed = set(cfg["include_domains"] or [])
    start = cfg["start_published_date"]
    hits = []
    for i, score in _rank(backend, query):
        d = CORPUS[i]
        if allowed and d["host"] not in allowed:
            continue
        if start and d["published"] < start:
            continue
        hits.append({"id": d["id"], "url": d["url"], "title": d["title"], "published": d["published"],
                     "text": snippet(d, backend), "score": round(score, 4)})
        if len(hits) >= int(cfg["num_results"]):
            break
    return hits
