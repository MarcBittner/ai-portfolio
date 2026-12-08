from __future__ import annotations

from dataclasses import dataclass

from vsbench.corpus import Prospect


@dataclass(frozen=True)
class Chunk:
    doc: str
    text: str
    meta: str


def canonical(doc_id: str) -> str:
    return doc_id.split("-dup")[0]


def chunk_prospect(p: Prospect, words: int) -> list[Chunk]:
    """Fixed word windows with 25 percent overlap."""
    step = max(1, int(words * 0.75))
    out: list[Chunk] = []
    for d in p.docs:
        w = d.text.split()
        for start in range(0, max(1, len(w)), step):
            piece = w[start:start + words]
            if piece:
                out.append(Chunk(d.id, " ".join(piece), d.meta))
            if start + words >= len(w):
                break
    return out
