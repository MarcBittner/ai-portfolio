"""Per-tenant document index: OCR repair, redaction, structure-aware chunks, hybrid retrieval."""

import hashlib
import math
import re
from dataclasses import dataclass, field

from dmemo.ocr import repair
from dmemo.redact import redact

_TOK = re.compile(r"[a-z0-9$%.,]+")
_WORD = re.compile(r"[a-z0-9]+")
STOP = {"the", "a", "an", "of", "to", "is", "are", "in", "and", "or", "what", "how", "does", "do",
        "for", "per", "this", "that", "it", "on", "be", "by", "with", "as", "at", "has", "have"}
DIM = 256


def tokens(text: str) -> list[str]:
    out = []
    for w in _WORD.findall(text.lower()):
        if w not in STOP:
            out.append(w[:-1] if len(w) > 4 and w.endswith("s") else w)
    return out


def embed(text: str) -> list[float]:
    v = [0.0] * DIM
    for t in tokens(text):
        for g in {t, *(t[i:i + 3] for i in range(max(len(t) - 2, 1)))}:
            h = int.from_bytes(hashlib.md5(g.encode()).digest()[:4], "big")
            v[h % DIM] += 1.0 if h & 1 << 31 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def classify(title: str) -> str:
    t = title.lower()
    if "amendment" in t:
        return "lease_amendment"
    for key, name in (("ground lease", "ground_lease"), ("interconnection", "interconnection"),
                      ("power purchase", "ppa"), ("permit", "permit"), ("title", "title")):
        if key in t:
            return name
    return "correspondence"


@dataclass
class Chunk:
    doc: str
    page: int
    start: int
    end: int
    text: str
    heading: str
    dtype: str
    toks: list[str] = field(default_factory=list)
    vec: list[float] = field(default_factory=list)


@dataclass
class Page:
    text: str
    info: dict
    redactions: dict


@dataclass
class Doc:
    id: str
    file: str
    title: str
    date: str
    dtype: str
    pages: list[Page]


class Index:
    def __init__(self, bundle: list[dict], ocr_repair: bool = True):
        self.docs: dict[str, Doc] = {}
        self.chunks: list[Chunk] = []
        for d in bundle:
            pages = []
            for raw in d["pages"]:
                text, info = repair(raw, ocr_repair)
                text, red = redact(text)
                pages.append(Page(text, info, red))
            dtype = classify(d["title"])
            self.docs[d["id"]] = Doc(d["id"], d["file"], d["title"], d["date"], dtype, pages)
            for pi, pg in enumerate(pages, 1):
                self._chunk(self.docs[d["id"]], pi, pg.text)
        n = len(self.chunks)
        self.avg = sum(len(c.toks) for c in self.chunks) / max(n, 1)
        df: dict[str, int] = {}
        for c in self.chunks:
            for t in set(c.toks):
                df[t] = df.get(t, 0) + 1
        self.idf = {t: math.log(1 + (n - k + 0.5) / (k + 0.5)) for t, k in df.items()}

    def _chunk(self, doc: Doc, page: int, text: str) -> None:
        pos = 0
        for para in re.split(r"\n\s*\n", text):
            i = text.find(para, pos)
            pos = i + len(para)
            if not para.strip():
                continue
            m = re.match(r"\s*((?:Condition\s+)?\d+[.)]?\s+[A-Z][A-Za-z -]{2,30}\.|[A-Z]\.|Schedule [A-Z\-I]+\.)", para)
            c = Chunk(doc.id, page, i, i + len(para), para, m.group(1).strip() if m else "", doc.dtype)
            c.toks = tokens(para + " " + doc.title)
            c.vec = embed(para + " " + doc.title)
            self.chunks.append(c)

    def search(self, query: str, dtypes: tuple[str, ...] | None = None, k: int = 6) -> list[dict]:
        q = tokens(query)
        qv = embed(query)
        pool = [c for c in self.chunks if dtypes is None or c.dtype in dtypes]
        bm = []
        for c in pool:
            tf: dict[str, int] = {}
            for t in c.toks:
                tf[t] = tf.get(t, 0) + 1
            s = 0.0
            for t in q:
                f = tf.get(t, 0)
                if f:
                    s += self.idf.get(t, 0) * f * 2.5 / (f + 1.5 * (0.25 + 0.75 * len(c.toks) / self.avg))
            bm.append(s)
        cos = [sum(a * b for a, b in zip(qv, c.vec, strict=True)) for c in pool]
        fused = [0.0] * len(pool)
        for scores in (bm, cos):
            for rank, i in enumerate(sorted(range(len(pool)), key=lambda j: -scores[j])):
                fused[i] += 1 / (60 + rank)
        order = sorted(range(len(pool)), key=lambda j: -fused[j])[:k]
        return [{"chunk": pool[i], "score": round(fused[i], 5), "bm25": round(bm[i], 3),
                 "cos": round(cos[i], 3)} for i in order]
