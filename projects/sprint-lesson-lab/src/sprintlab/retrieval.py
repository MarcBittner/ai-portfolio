"""The code shown in the live lecture: chunk, BM25, rerank, and mean reciprocal rank (MRR) on a small answer key."""

from __future__ import annotations

import math
import re
from collections import Counter

CORPUS = {
    "d01": "Chunking splits a document into passages before indexing. Keep chunks around two hundred tokens and overlap them so a sentence is not cut in half.",
    "d02": "BM25 is a keyword ranking function. It scores a passage by how often the query terms appear, discounts common words, and normalises for passage length.",
    "d03": "Embeddings map text to vectors so that passages with similar meaning sit close together. A vector database finds the nearest vectors to a query vector.",
    "d04": "Hybrid search combines keyword scores with vector similarity. Keywords catch exact names and error codes, vectors catch paraphrases.",
    "d05": "A cross-encoder reranker reads the query and one passage together and returns a relevance score. Run it only on the top few candidates because it is slow.",
    "d06": "Mean reciprocal rank averages one divided by the rank of the first correct passage. A score of one means the right passage is always first.",
    "d07": "LLM-as-a-judge asks a model to grade an answer against a rubric. Calibrate the judge on answers a human has already graded before trusting it.",
    "d08": "Tool calling lets a model request a function with JSON arguments. The program runs the function and returns the result to the model for the next step.",
    "d09": "The Model Context Protocol lets an agent discover tools and data from a server through one common interface instead of custom glue for each tool.",
    "d10": "LoRA fine-tuning trains small low-rank matrices beside frozen model weights, so a model adapts to a task with far less memory than full fine-tuning.",
    "d11": "Retrieval-augmented generation first retrieves passages for the question and then asks the model to answer using only those passages, citing them.",
    "d12": "Evaluate retrieval separately from generation. Hit rate at k asks whether any correct passage is in the top k; mean reciprocal rank asks how high it is.",
}

QUESTIONS = [
    ("q1", "how do I rank passages by keyword frequency", "d02"),
    ("q2", "which score tells me how high the first correct passage sits", "d06"),
    ("q3", "read the query and passage together to score relevance", "d05"),
    ("q4", "find nearest vectors for a query", "d03"),
    ("q5", "combine exact keywords with paraphrase matching", "d04"),
    ("q6", "grade an answer against a rubric using a model", "d07"),
    ("q7", "how should I cut a document before indexing", "d01"),
    ("q8", "model asks the program to run a function with JSON arguments", "d08"),
    ("q9", "answer using only retrieved passages and cite them", "d11"),
    ("q10", "check whether any correct passage is in the top k", "d12"),
    ("q11", "adapt a model without training all weights", "d10"),
    ("q12", "one common interface for agent tools", "d09"),
    ("q13", "why is the slow scoring model only run on a few candidates", "d05"),
    ("q14", "what does a score of one mean for the first correct passage", "d06"),
    ("q15", "how do keyword ranking and meaning-based search work together", "d04"),
    ("q16", "should retrieval and generation be measured on their own", "d12"),
    ("q17", "what grounds a model answer in the passages it was given", "d11"),
    ("q18", "how does keyword ranking handle very common words", "d02"),
]

STOP = frozenset(["a", "an", "the", "of", "to", "in", "is", "it", "and", "or", "for", "how", "do", "i", "with", "by", "on", "at", "as", "be", "that", "this", "so", "not", "are", "can", "its", "than", "from"])


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


class Bm25:
    def __init__(self, corpus: dict[str, str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = {i: Counter(tokens(t)) for i, t in corpus.items()}
        self.len = {i: sum(c.values()) for i, c in self.docs.items()}
        self.avg = sum(self.len.values()) / len(self.len)
        n = len(self.docs)
        df = Counter(t for c in self.docs.values() for t in c)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query: str, doc_id: str) -> float:
        tf, total = self.docs[doc_id], 0.0
        for t in tokens(query):
            if t in tf:
                f = tf[t]
                total += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[doc_id] / self.avg))
        return total

    def search(self, query: str, k: int = 5) -> list[tuple[str, float]]:
        ranked = sorted(((i, self.score(query, i)) for i in self.docs), key=lambda p: (-p[1], p[0]))
        return ranked[:k]


def stems(words: list[str]) -> list[str]:
    return [w[:5] for w in words]


def rerank(query: str, candidates: list[tuple[str, float]], corpus: dict[str, str] = CORPUS) -> list[tuple[str, float]]:
    """Stand-in for a cross-encoder: reads the query and one passage together and rewards stem overlap, adjacent query pairs and an early first match.
    A real cross-encoder replaces this function; the surrounding pipeline does not change."""
    q = stems(tokens(query))
    qpairs = set(zip(q, q[1:], strict=False))
    out = []
    for doc_id, _ in candidates:
        p = stems(tokens(corpus[doc_id]))
        overlap = len(set(q) & set(p)) / max(len(set(q)), 1)
        pairs = len(qpairs & set(zip(p, p[1:], strict=False))) / max(len(qpairs), 1)
        first = next((i for i, w in enumerate(p) if w in q), len(p))
        out.append((doc_id, round(overlap + 0.5 * pairs + 0.2 * (1 - first / max(len(p), 1)), 4)))
    return sorted(out, key=lambda p: (-p[1], p[0]))


def reciprocal_rank(ranked: list[str], gold: str) -> float:
    return 1 / (ranked.index(gold) + 1) if gold in ranked else 0.0


def evaluate(use_rerank: bool, k: int = 5, pool: int = 5) -> dict:
    bm = Bm25(CORPUS)
    rows, rr, hits = [], [], 0
    for qid, query, gold in QUESTIONS:
        cands = bm.search(query, pool)
        ranked = rerank(query, cands) if use_rerank else cands
        ids = [d for d, _ in ranked][:k]
        r = reciprocal_rank(ids, gold)
        rr.append(r)
        hits += gold in ids[:3]
        rows.append({"id": qid, "query": query, "gold": gold, "ranked": ids, "rr": round(r, 3)})
    return {"reranked": use_rerank, "mrr": round(math.fsum(rr) / len(rr), 3), "hit_at_3": round(hits / len(rr), 3), "questions": len(rr), "rows": rows}
