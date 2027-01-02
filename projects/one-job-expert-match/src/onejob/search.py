"""Puts jobs in order: keywords (FTS5 bm25), meaning (latent semantic analysis) and both together.

The order never decides anything. The decision looks up the facts of every job.
"""
import json
import math
import re
import sqlite3
from collections import Counter

from .corpus import DATA

STOP = set("""the a an of to and or in on for at by with was were is are be been had has have it its that this
as from must shall who their them they than one led work within before years year system systems agency""".split())
TOKEN = re.compile(r"\b\w\w+\b")
RRF = 60


def words(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


def job_text(job: dict) -> str:
    return f"{job['role']}. {job['office']}. {job['text']}"


def fuse(*orders: list[str]) -> list[str]:
    """Reciprocal rank fusion: each list adds 1 / (60 + rank)."""
    score: dict[str, float] = {}
    for order in orders:
        for rank, job in enumerate(order, 1):
            score[job] = score.get(job, 0.0) + 1.0 / (RRF + rank)
    return sorted(score, key=lambda j: (-score[j], j))


class Search:
    def __init__(self, jobs: dict, vectors: dict | None = None):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE VIRTUAL TABLE jobs_fts USING fts5(job UNINDEXED, text)")
        self.db.executemany("INSERT INTO jobs_fts VALUES (?,?)", [(k, job_text(j)) for k, j in sorted(jobs.items())])
        self.db.commit()
        self.vectors = vectors or json.loads((DATA / "vectors.json").read_text())
        self.vocabulary = {w: i for i, w in enumerate(self.vectors["vocabulary"])}

    def keywords(self, query: str) -> list[str]:
        terms = sorted({w for w in words(query) if w not in STOP})
        if not terms:
            return []
        match = " OR ".join(f'"{t}"' for t in terms)
        return [r[0] for r in self.db.execute(
            "SELECT job FROM jobs_fts WHERE jobs_fts MATCH ? ORDER BY bm25(jobs_fts), job", (match,))]

    def embed(self, query: str) -> list[float]:
        """The same steps as the fitted TF-IDF and SVD, written out in plain Python."""
        counts = Counter(w for w in words(query) if w in self.vocabulary)
        weights = {self.vocabulary[w]: (1 + math.log(n)) * self.vectors["idf"][self.vocabulary[w]]
                   for w, n in counts.items()}
        norm = math.sqrt(sum(v * v for v in weights.values())) or 1.0
        return [sum(row[i] * v / norm for i, v in weights.items()) for row in self.vectors["components"]]

    def meaning(self, query: str) -> list[str]:
        q = self.embed(query)
        size = math.sqrt(sum(v * v for v in q))
        if not size:
            return []

        def cosine(doc):
            length = math.sqrt(sum(b * b for b in doc)) or 1.0
            return sum(a * b for a, b in zip(q, doc, strict=True)) / (size * length)

        scores = {job: cosine(doc) for job, doc in self.vectors["jobs"].items()}
        return sorted(scores, key=lambda j: (-scores[j], j))
