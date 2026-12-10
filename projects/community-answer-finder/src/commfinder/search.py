"""Keyword (SQLite FTS5 BM25) and meaning (concept vectors) over threads, fused by rank."""

import math
import re
import sqlite3
from collections import Counter

from .forum import PUBLIC, Message
from .guard import is_injection

STOP = set("""
a an and are as at be been but by can could did do does for from get got had has have how i
if in into is it its just me my of on one or our out so some someone than that the their
them then there these they this to too two up us was we what when where which who why will
with would you your anyone any all about after before also not no yes please use using way
best right
""".split())  # noqa: SIM905

# Stands in for an embedding model so results are reproducible and free: words in one row share a
# vector dimension. Swapping in real embeddings only changes `embed`.
CONCEPTS = {
    "duplicate": "duplicate duplicates twice double copies copy repeated dedupe idempotent second",
    "webhook": "webhook webhooks callback callbacks endpoint delivery notification notifications",
    "auth_sign": "signature signed hmac verify verification tampered",
    "ratelimit": "429 throttled throttle throttling ratelimit limit quota backfill bulk",
    "crm": "crm salesforce hubspot contact contacts leads pipeline",
    "sync": "sync syncs syncing connector integration integrations push zapier trigger",
    "warehouse": "warehouse snowflake bigquery parquet export dbt sql raw",
    "slow": "slow slowness laggy lag latency speed faster performance takes seconds timeout",
    "dashboard": "dashboard dashboards chart charts report reports graph view funnel funnels",
    "login": "sso saml okta login signin sign password authentication",
    "privacy": "gdpr erase erasure delete deletion remove forget privacy ccpa",
    "identity": "identify anonymous merge merged visitors people profile histories",
    "outage": "down outage missed lost retry retries retried offline unavailable",
    "digest": "digest summary recap weekly newsletter roundup",
    "event": "meetup call webinar session talk demo",
    "onboarding": "onboarding activation signup signups new join joins",
}
_WORD2CONCEPT = {w: c for c, words in CONCEPTS.items() for w in words.split()}


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9_]+", text.lower()) if t not in STOP and len(t) > 1]


def embed(text: str) -> dict[str, float]:
    vec = Counter(_WORD2CONCEPT[t] for t in tokens(text) if t in _WORD2CONCEPT)
    norm = math.sqrt(math.fsum(v * v for v in vec.values()))
    return {k: v / norm for k, v in vec.items()} if norm else {}


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    return math.fsum(v * b.get(k, 0.0) for k, v in a.items())


class Index:
    def __init__(self, messages: list[Message], titles: dict[str, str]):
        self.messages = list(messages)
        self.titles = dict(titles)
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE VIRTUAL TABLE docs USING fts5(thread UNINDEXED, "
                        "channel UNINDEXED, title, body, tokenize='porter unicode61')")
        self.vectors: dict[str, dict[str, float]] = {}
        self.channel: dict[str, str] = {}
        for tid in {m.thread for m in self.messages}:
            self._index_thread(tid)

    def thread(self, tid: str) -> list[Message]:
        return [m for m in self.messages if m.thread == tid]

    def _index_thread(self, tid: str) -> None:
        self.channel[tid] = self.thread(tid)[0].channel
        self.db.execute("DELETE FROM docs WHERE thread = ?", (tid,))
        # Messages that read as instructions to the assistant are never searchable.
        posts = [m for m in self.thread(tid) if not is_injection(m.text)]
        if not posts:
            self.vectors.pop(tid, None)
            return
        body = " ".join(m.text for m in posts)
        self.db.execute("INSERT INTO docs VALUES (?,?,?,?)",
                        (tid, posts[0].channel, self.titles[tid], body))
        self.vectors[tid] = embed(f"{self.titles[tid]} {body}")

    def add(self, message: Message, title: str) -> None:
        self.messages.append(message)
        self.titles.setdefault(message.thread, title)
        self._index_thread(message.thread)

    def keyword(self, query: str, allowed: set[str]) -> list[tuple[str, float]]:
        terms = tokens(query)
        if not terms:
            return []
        match = " OR ".join(f'"{t}"' for t in terms)
        marks = ",".join("?" * len(allowed))
        rows = self.db.execute(
            f"SELECT thread, bm25(docs, 0, 0, 3.0, 1.0) FROM docs WHERE docs MATCH ? "
            f"AND channel IN ({marks}) ORDER BY 2, thread", (match, *sorted(allowed))).fetchall()
        return [(t, -s) for t, s in rows]

    def semantic(self, query: str, allowed: set[str]) -> list[tuple[str, float]]:
        q = embed(query)
        scored = [(t, cosine(q, v)) for t, v in self.vectors.items() if self.channel[t] in allowed]
        return sorted((x for x in scored if x[1] >= 0.25), key=lambda x: (-x[1], x[0]))

    def search(self, query: str, mode: str = "hybrid", channels: tuple[str, ...] = PUBLIC,
               k: int = 5) -> list[dict]:
        # Access is applied inside both retrievers, never as a filter on the fused list.
        allowed = set(channels)
        kw = self.keyword(query, allowed) if mode in ("hybrid", "keyword") else []
        sem = self.semantic(query, allowed) if mode in ("hybrid", "semantic") else []
        kw_rank = {t: i for i, (t, _) in enumerate(kw, 1)}
        sem_rank = {t: i for i, (t, _) in enumerate(sem, 1)}
        sem_score = dict(sem)
        fused = {}
        for ranks in (kw_rank, sem_rank):
            for t, r in ranks.items():
                fused[t] = fused.get(t, 0.0) + 1.0 / (10 + r)
        order = sorted(fused, key=lambda t: (-fused[t], -sem_score.get(t, 0.0), t))[:k]
        q_terms = {stem(t) for t in tokens(query)}
        out = []
        for t in order:
            posts = [m for m in self.thread(t) if not is_injection(m.text)]
            text = " ".join([self.titles[t], *(m.text for m in posts)])
            hits = q_terms & {stem(x) for x in tokens(text)}
            out.append({
                "thread": t, "title": self.titles[t], "channel": self.channel[t],
                "keyword_rank": kw_rank.get(t), "semantic_rank": sem_rank.get(t),
                "similarity": round(sem_score.get(t, 0.0), 2), "score": round(fused[t], 4),
                "term_coverage": round(len(hits) / len(q_terms), 2) if q_terms else 0.0,
                "messages": [vars(m) for m in posts],
            })
        return out


def stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def supported(hit: dict) -> bool:
    return hit["similarity"] >= 0.45 or hit["term_coverage"] >= 0.6
