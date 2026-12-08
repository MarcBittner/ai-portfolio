from dataclasses import dataclass

from ragbench.corpus import Doc
from ragbench.text import sentences

CHUNKERS = ("fixed", "sentence", "recursive")


@dataclass(frozen=True)
class Chunk:
    id: str
    doc_id: str
    text: str


def _fixed(words: list[str], size: int, overlap: int) -> list[str]:
    step = max(1, size - overlap)
    out = []
    for i in range(0, len(words), step):
        out.append(" ".join(words[i:i + size]))
        if i + size >= len(words):
            break
    return out


def _sentence(text: str, size: int, overlap: int) -> list[str]:
    sents = sentences(text)
    out: list[list[str]] = []
    cur: list[str] = []
    for s in sents:
        n = len(s.split())
        if cur and sum(len(x.split()) for x in cur) + n > size:
            out.append(cur)
            tail = []
            budget = overlap
            for x in reversed(cur):
                w = len(x.split())
                if w > budget:
                    break
                tail.insert(0, x)
                budget -= w
            cur = tail
        cur = [*cur, s]
    if cur and (not out or cur != out[-1]):
        out.append(cur)
    return [" ".join(c) for c in out]


def _recursive(text: str, size: int, overlap: int) -> list[str]:
    def split(piece: str, level: int) -> list[str]:
        if len(piece.split()) <= size:
            return [piece]
        if level == 0:
            parts = [p for p in piece.split("\n") if p.strip()]
        elif level == 1:
            parts = sentences(piece)
        elif level == 2:
            parts = [p for p in piece.replace(";", ";\n").replace(",", ",\n").split("\n")
                     if p.strip()]
        else:
            return _fixed(piece.split(), size, overlap)
        if len(parts) <= 1:
            return split(piece, level + 1)
        return [c for p in parts for c in split(p, level + 1)]

    pieces = split(text, 0)
    merged: list[str] = []
    cur = ""
    for p in pieces:
        if cur and len((cur + " " + p).split()) > size:
            merged.append(cur)
            cur = p
        else:
            cur = f"{cur} {p}".strip()
    if cur:
        merged.append(cur)
    return merged


def chunk_corpus(docs: tuple[Doc, ...] | list[Doc], chunker: str, size: int,
                 overlap: int) -> list[Chunk]:
    if chunker not in CHUNKERS:
        raise ValueError(f"unknown chunker: {chunker}")
    out: list[Chunk] = []
    for d in docs:
        full = f"{d.title}. {d.text}"
        if chunker == "fixed":
            parts = _fixed(full.split(), size, overlap)
        elif chunker == "sentence":
            parts = _sentence(full, size, overlap)
        else:
            parts = _recursive(full, size, overlap)
        for i, p in enumerate(parts):
            out.append(Chunk(f"{d.id}#{i}", d.id, p))
    return out
