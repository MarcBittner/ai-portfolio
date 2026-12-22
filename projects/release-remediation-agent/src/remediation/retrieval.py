"""Ingestion, chunking, embeddings, retrieval and re-ranking. Documents above the caller's clearance are removed before anything is scored."""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

CORPUS = Path(__file__).parent / "corpus"
STOP = frozenset(
    "a an and are as at be by can do does for from how if in is it its may must no not of on or our that the then this to we "
    "what when where which who with".split()
)


def words(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        for suffix in ("ing", "ies", "ed", "es", "s"):
            if w.endswith(suffix) and len(w) - len(suffix) >= 3:
                w = w[: -len(suffix)]
                break
        out.append(w)
    return out


class HashEmbeddings(Embeddings):
    """Local hashed word and character-trigram vectors, so the demo needs no embedding service. A hosted model plugs into the same interface."""

    DIM = 1024

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.DIM
        for w in words(text):
            padded = f"#{w}#"
            for feature, weight in [(w, 2.0)] + [(padded[i : i + 3], 0.5) for i in range(len(padded) - 2)]:
                v[int.from_bytes(hashlib.blake2b(feature.encode(), digest_size=4).digest(), "big") % self.DIM] += weight
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


def load() -> list[Document]:
    docs = []
    for path in sorted(CORPUS.glob("*.md")):
        _, front, body = path.read_text().split("---\n", 2)
        meta = dict(line.split(": ", 1) for line in front.strip().splitlines())
        docs.append(Document(page_content=body.strip(), metadata=meta))
    return docs


def chunk(docs: list[Document], strategy: str) -> list[Document]:
    out = []
    for d in docs:
        if strategy == "headings":
            parts = MarkdownHeaderTextSplitter([("##", "section")]).split_text(d.page_content)
        else:
            parts = RecursiveCharacterTextSplitter(chunk_size=220, chunk_overlap=30).create_documents([d.page_content])
        for i, p in enumerate(parts):
            meta = {**d.metadata, **p.metadata, "chunk": f"{d.metadata['id']}#{i + 1}"}
            out.append(Document(id=meta["chunk"], page_content=f"{meta['title']}. {p.page_content}", metadata=meta))
    return out


class Index:
    STRATEGIES = ("keyword", "vector", "hybrid", "hybrid+rerank")

    def __init__(self, chunking: str = "headings"):
        self.chunks = {c.id: c for c in chunk(load(), chunking)}
        self.store = InMemoryVectorStore(HashEmbeddings())
        self.store.add_documents(list(self.chunks.values()), ids=list(self.chunks))
        self.tf = {i: Counter(words(c.page_content)) for i, c in self.chunks.items()}

    def visible(self, role: str) -> set[str]:
        return {i for i, c in self.chunks.items() if c.metadata["audience"] in ("all", role)}

    def _bm25(self, query: str, ids: set[str]) -> list[tuple[str, float]]:
        # statistics come from the visible set only, so a restricted document cannot shift another user's ranking
        if not ids:
            return []
        avg = sum(sum(self.tf[i].values()) for i in ids) / len(ids)
        scores = dict.fromkeys(ids, 0.0)
        for term in set(words(query)):
            df = sum(1 for i in ids if term in self.tf[i])
            if not df:
                continue
            idf = math.log(1 + (len(ids) - df + 0.5) / (df + 0.5))
            for i in ids:
                f = self.tf[i][term]
                scores[i] += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * sum(self.tf[i].values()) / avg))
        return sorted(((i, s) for i, s in scores.items() if s > 0), key=lambda x: (-x[1], x[0]))

    def _dense(self, query: str, ids: set[str]) -> list[tuple[str, float]]:
        hits = self.store.similarity_search_with_score(query, k=len(self.chunks), filter=lambda d: d.id in ids)
        return sorted(((d.id, s) for d, s in hits if s > 0.08), key=lambda x: (-x[1], x[0]))

    def search(self, query: str, role: str, strategy: str = "hybrid+rerank", k: int = 4) -> list[dict]:
        ids = self.visible(role)
        if strategy == "keyword":
            ranked = self._bm25(query, ids)
        elif strategy == "vector":
            ranked = self._dense(query, ids)
        else:
            fused: dict[str, float] = {}
            for leg in (self._bm25(query, ids), self._dense(query, ids)):
                for rank, (i, _) in enumerate(leg[:12]):
                    fused[i] = fused.get(i, 0.0) + 1 / (60 + rank)
            ranked = sorted(fused.items(), key=lambda x: (-x[1], x[0]))
            if strategy == "hybrid+rerank":
                ranked = self._rerank(query, ranked[:12])
        return [{"chunk": i, "doc": self.chunks[i].metadata["id"], "title": self.chunks[i].metadata["title"],
                 "score": round(s, 4), "text": self.chunks[i].page_content} for i, s in ranked[:k]]

    def _rerank(self, query: str, fused: list[tuple[str, float]]) -> list[tuple[str, float]]:
        """Second pass over the fused candidates: title match and query-term coverage, which rank fusion does not see."""
        q = set(words(query))
        out = []
        for i, base in fused:
            coverage = len(q & set(self.tf[i])) / (len(q) or 1)
            title = len(q & set(words(self.chunks[i].metadata["title"]))) / (len(q) or 1)
            out.append((i, coverage + 1.5 * title + 10 * base))
        return sorted(out, key=lambda x: (-x[1], x[0]))
