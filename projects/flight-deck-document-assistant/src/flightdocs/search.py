import math
import re
from collections import Counter

from .chunk import Chunk
from .corpus import DOCS

STOP = {
    "a", "an", "the", "of", "to", "in", "on", "for", "and", "or", "is", "are",
    "be", "do", "does", "did", "how", "what", "which", "when", "where", "why", "i", "you",
    "it", "this", "that", "with", "at", "by", "from", "as", "can", "should", "my", "me",
    "tell", "about", "much",
}
SYN = {"inoperative": "inop", "broken": "inop", "failed": "failure", "fails": "failure", "maximum": "max", "minimum": "min", "depart": "dispatch"}
ID_RE = re.compile(r"\b([A-Za-z]{1,3})[- ]?(\d{1,4})\b")
DIM = 512
SEC_REF = re.compile(r"\(section (\d+\.\d+)\)")


def norm_ids(text: str) -> str:
    """Canonical alert and equipment-list codes: 'hyd21' and 'HYD 21' become 'hyd-21'."""
    return ID_RE.sub(lambda m: f"{m.group(1).lower()}-{m.group(2)}", text)


def stem(t: str) -> str:
    if len(t) > 5 and t.endswith(("ced", "ged", "sed", "ved", "zed")):
        t = t[:-1]
    elif len(t) > 5 and t.endswith("ed"):
        t = t[:-2]
    elif len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
        t = t[:-1]
    return SYN.get(t, t)


def tokens(text: str) -> list[str]:
    return [stem(t) for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", norm_ids(text).lower())]


def content(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOP]


def ids_in(text: str) -> set[str]:
    return {f"{a.lower()}-{b}" for a, b in ID_RE.findall(text)}


class Index:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self.docs = [content(DOCS[c.doc] + " " + c.title + " " + c.text) for c in chunks]
        self.tf = [Counter(d) for d in self.docs]
        self.avg = sum(map(len, self.docs)) / len(self.docs)
        df = Counter(t for d in self.docs for t in set(d))
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.vecs = [self._embed(d) for d in self.docs]

    def bm25(self, q: list[str]) -> list[float]:
        out = []
        for tf, d in zip(self.tf, self.docs, strict=True):
            s = 0.0
            for t in q:
                f = tf.get(t, 0)
                if f:
                    s += self.idf[t] * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * len(d) / self.avg))
            out.append(s)
        return out

    @staticmethod
    def _embed(toks: list[str]) -> dict[int, float]:
        """Hashed word, bigram and character-trigram features: a small dense-retrieval stand-in that needs no model."""
        v: Counter = Counter()
        for i, t in enumerate(toks):
            v[hash_feat("w" + t)] += 1.0
            if i:
                v[hash_feat("b" + toks[i - 1] + "_" + t)] += 0.7
            for j in range(len(t) - 2):
                v[hash_feat("c" + t[j : j + 3])] += 0.3
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {k: x / norm for k, x in v.items()}

    def cosine(self, q: list[str]) -> list[float]:
        qv = self._embed(q)
        return [sum(w * v.get(k, 0.0) for k, w in qv.items()) for v in self.vecs]


def hash_feat(s: str) -> int:
    h = 2166136261
    for ch in s.encode():
        h = ((h ^ ch) * 16777619) & 0xFFFFFFFF
    return h % DIM


def ranks(scores: list[float]) -> dict[int, int]:
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    return {i: r for r, i in enumerate(order) if scores[i] > 0}


def retrieve(index: Index, query: str, strategy: str = "hybrid_rerank", k: int = 5) -> list[dict]:
    q = content(query)
    bm, cos = index.bm25(q), index.cosine(q)
    if strategy == "bm25":
        score = bm
    else:
        rb, rc = ranks(bm), ranks(cos)
        score = [1 / (60 + rb[i]) + 1 / (60 + rc[i]) if i in rb and i in rc else (1 / (60 + rb[i]) if i in rb else 1 / (60 + rc.get(i, 10**6))) for i in range(len(bm))]
        if strategy == "hybrid_rerank":
            qids = ids_in(norm_ids(query))
            qset = set(q)
            for i, c in enumerate(index.chunks):
                text_ids = ids_in(norm_ids(c.text))
                title = set(content(c.title))
                covered = len(qset & set(index.docs[i])) / len(qset) if qset else 0.0
                score[i] += 0.012 * covered**3 + 0.02 * len(qids & text_ids) + 0.004 * len(title & qset) + (0.02 if c.key and c.key.lower() in qids else 0.0)
            _lift_referenced(index.chunks, score, qids)
    top = sorted(range(len(score)), key=lambda i: -score[i])[:k]
    return [{"chunk": index.chunks[i], "score": round(score[i], 5), "bm25": round(bm[i], 3), "cosine": round(cos[i], 3)} for i in top if score[i] > 0]


def _lift_referenced(chunks: list[Chunk], score: list[float], qids: set[str]) -> None:
    """When the question names an alert, rank the procedure its row points to right behind the row."""
    for i, row in enumerate(chunks):
        m = SEC_REF.search(row.text)
        if not (m and row.key and row.key.lower() in qids):
            continue
        for j, c in enumerate(chunks):
            if c.doc == row.doc and c.sec == m.group(1):
                score[j] = max(score[j], score[i] - 1e-4)


def coverage(index: Index, query: str, hits: list[dict]) -> float:
    """Share of the question's content words found in the top three retrieved chunks. Low coverage means the documents do not say."""
    q = set(content(query))
    if not q:
        return 0.0
    seen = set()
    for h in hits[:3]:
        seen |= set(content(DOCS[h["chunk"].doc] + " " + h["chunk"].title + " " + h["chunk"].text))
    return len(q & seen) / len(q)
