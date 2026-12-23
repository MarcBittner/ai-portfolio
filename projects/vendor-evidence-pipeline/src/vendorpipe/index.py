"""Chunking, hashed bag-of-words embeddings and cosine search: an offline stand-in for an embedding model and vector store."""
import hashlib
import math
import re

DIM = 512
STOP = {"a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "is", "it", "of", "on", "or", "that", "the", "to",
        "with", "within", "do", "does", "your", "we", "our"}


def chunk(text: str, size: int = 400, hard: bool = False) -> list[str]:
    text = re.sub(r"[ \t]+", " ", text).strip()
    if hard:
        return [text[i:i + size] for i in range(0, len(text), size)]
    out, cur = [], ""
    for sentence in re.split(r"(?<=[.?!])\s+", text.replace("\n", " ")):
        if cur and len(cur) + len(sentence) + 1 > size:
            out.append(cur)
            cur = ""
        cur = f"{cur} {sentence}".strip()
    return out + [cur] if cur else out


def embed(text: str) -> dict[int, float]:
    vec: dict[int, float] = {}
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in STOP:
            continue
        word = word[:-1] if len(word) > 3 and word.endswith("s") else word
        i = int.from_bytes(hashlib.blake2s(word.encode(), digest_size=4).digest(), "big") % DIM
        vec[i] = vec.get(i, 0.0) + 1.0
    norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return {i: v / norm for i, v in vec.items()}


class Index:
    def __init__(self):
        self.rows: list[dict] = []

    def replace(self, doc: str, rows: list[dict]) -> None:
        self.rows = [r for r in self.rows if r["doc"] != doc] + rows

    def search(self, query: str, k: int = 3) -> list[dict]:
        q = embed(query)
        scored = [(sum(v * r["vector"].get(i, 0.0) for i, v in q.items()), r) for r in self.rows]
        scored.sort(key=lambda s: -s[0])
        return [{**r, "score": round(s, 3)} for s, r in scored[:k] if s > 0]
