"""Chunking with exact character offsets, then BM25 + hashed-embedding hybrid retrieval."""

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass
from itertools import pairwise

from casefile.corpus import DOC_BY_ID, DOCS
from casefile.pii import Redaction, Redactor
from casefile.text import content_stems

DIM = 256
RRF_K = 60
_SENT = re.compile(r"\S.*?(?:[.!?](?=\s|$)|$)")


@dataclass(frozen=True)
class Chunk:
    id: int
    doc: str
    page: int
    start: int
    end: int
    text: str


class CaseIndex:
    def __init__(self) -> None:
        red = Redactor()
        self.pages: dict[tuple[str, int], str] = {}
        self.redactions: list[Redaction] = []
        for d in DOCS:
            for n, raw in enumerate(d.pages, 1):
                text, recs = red.redact(d.id, n, raw)
                self.pages[(d.id, n)] = text
                self.redactions.extend(recs)
        self.chunks = self._chunk()
        self.tf = [Counter(content_stems(c.text)) for c in self.chunks]
        self.lens = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.lens) / max(1, len(self.lens))
        self.df: Counter = Counter()
        for t in self.tf:
            self.df.update(t.keys())
        self.vecs = [_embed(c.text) for c in self.chunks]

    def _chunk(self) -> list[Chunk]:
        out: list[Chunk] = []
        for d in DOCS:
            for n in range(1, len(d.pages) + 1):
                text = self.pages[(d.id, n)]
                spans: list[tuple[int, int]] = []
                off = 0
                for line in text.split("\n"):
                    if d.type == "transcript":
                        spans.append((off, off + len(line)))
                    else:
                        for m in _SENT.finditer(line):
                            spans.append((off + m.start(), off + m.end()))
                    off += len(line) + 1
                if d.type == "transcript":
                    spans = [
                        (spans[i][0], spans[min(i + 1, len(spans) - 1)][1])
                        for i in range(0, len(spans), 2)
                    ]
                for s, e in spans:
                    if e > s:
                        out.append(Chunk(len(out), d.id, n, s, e, text[s:e]))
        return out

    def page_text(self, doc: str, page: int) -> str:
        return self.pages[(doc, page)]

    def bm25(self, query: str, k1: float = 1.5, b: float = 0.75) -> list[float]:
        n = len(self.chunks)
        scores = [0.0] * n
        for t in set(content_stems(query)):
            df = self.df.get(t, 0)
            if not df:
                continue
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            for i in range(n):
                f = self.tf[i].get(t, 0)
                if f:
                    scores[i] += (
                        idf * f * (k1 + 1) / (f + k1 * (1 - b + b * self.lens[i] / (self.avg or 1)))
                    )
        return scores

    def dense(self, query: str) -> list[float]:
        q = _embed(query)
        return [sum(a * b for a, b in zip(q, v, strict=True)) for v in self.vecs]

    def hybrid(self, query: str) -> list[tuple[int, float]]:
        fused = [0.0] * len(self.chunks)
        for scores in (self.bm25(query), self.dense(query)):
            order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
            for rank, i in enumerate(order):
                fused[i] += 1.0 / (RRF_K + rank + 1)
        return sorted(enumerate(fused), key=lambda p: (-p[1], p[0]))

    def superseded_by(self, chunk: Chunk) -> str | None:
        d = DOC_BY_ID[chunk.doc]
        if d.amended_by and any(p in chunk.text for p in d.superseded_phrases):
            return d.amended_by
        return None


def _embed(text: str) -> list[float]:
    toks = content_stems(text)
    feats = toks + [f"{a}_{b}" for a, b in pairwise(toks)]
    vec = [0.0] * DIM
    for f in feats:
        h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
        vec[h % DIM] += 1.0 if (h >> 40) & 1 else -1.0
    norm = math.sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec] if norm else vec
