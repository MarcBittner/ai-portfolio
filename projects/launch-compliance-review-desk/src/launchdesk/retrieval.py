import math
import os
import re
from collections import Counter

import numpy as np

from .corpus import Section

STOP_WORDS = """
a an the of to in on for and or is are be by at it its we our they their them this that with from as do does
did can may must what when which who how long much many not no any if than then have has had will would should
someone something get gets there before after apply applies take
"""
STOP = set(STOP_WORDS.split())
# Plain-language words staff use, mapped to the words the policies use. Used only on the rewrite hop.
GLOSSARY = {
    "advert": "promotion", "ad": "promotion", "sure-fire": "guaranteed", "promise": "describe guaranteed",
    "money": "assets balance", "funds": "assets", "apart": "separately segregation", "supplier": "vendor",
    "information": "data", "contract": "agreement", "embargoed": "sanctioned", "region": "territories",
    "living": "located", "serve": "offered", "watch": "sanctions", "name": "match", "prove": "identity verification",
    "official": "politically exposed persons", "government": "politically exposed", "out": "withdraw",
    "text": "phone", "code": "confirmation",
}


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+(?:-[a-z]+)?", text.lower().replace(",", ""))
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words if w not in STOP]


def load_model():
    from model2vec import StaticModel

    return StaticModel.from_pretrained(os.environ.get("EMBED_MODEL", "minishlab/potion-base-8M"))


class Index:
    def __init__(self, sections: list[Section], model):
        self.sections = sections
        self.by_id = {s.id: s for s in sections}
        self.model = model
        self.docs = [Counter(tokens(f"{s.policy} {s.title} {s.text}")) for s in sections]
        self.avg = sum(sum(d.values()) for d in self.docs) / len(self.docs)
        df = Counter(t for d in self.docs for t in d)
        self.idf = {t: math.log(1 + (len(self.docs) - n + 0.5) / (n + 0.5)) for t, n in df.items()}
        self.rare = max(self.idf.values())
        self.vectors = self._embed([f"{s.title}. {s.text}" for s in sections])

    def _embed(self, texts: list[str]) -> np.ndarray:
        v = self.model.encode(texts)
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)

    def bm25(self, query: str) -> list[float]:
        q = tokens(query)
        scores = []
        for d in self.docs:
            norm = 1.2 * (0.25 + 0.75 * sum(d.values()) / self.avg)
            scores.append(sum(self.idf[t] * d[t] * 2.2 / (d[t] + norm) for t in q if t in d))
        return scores

    def cosine(self, query: str) -> list[float]:
        return (self.vectors @ self._embed([query])[0]).tolist()

    def coverage(self, query: str, i: int) -> float:
        """Share of the question's weight found in the section; unknown words count as rare."""
        q = set(tokens(query))
        total = sum(self.idf.get(t, self.rare) for t in q)
        return sum(self.idf[t] for t in q if t in self.docs[i]) / total if total else 0.0

    def search(self, query: str, mode: str, k: int = 4) -> list[dict]:
        lex = self.bm25(query)
        order_l = sorted(range(len(lex)), key=lambda i: -lex[i])
        rank_l = {i: r for r, i in enumerate(order_l, 1) if lex[i] > 0}
        if mode == "keyword":
            return [self._hit(i, query, lex[i], rank_l, {}) for i in order_l[:k] if lex[i] > 0]
        cos = self.cosine(query)
        rank_v = {i: r for r, i in enumerate(sorted(range(len(cos)), key=lambda i: -cos[i]), 1)}
        fused = {i: 1 / (60 + rank_v[i]) + (1 / (60 + rank_l[i]) if i in rank_l else 0) for i in rank_v}
        top = sorted(fused, key=lambda i: -fused[i])[:10]
        if mode == "full":
            title = set(tokens(query))
            score = {
                i: self.coverage(query, i)
                + 0.6 * max(cos[i], 0)
                + 0.15 * len(title & set(tokens(self.sections[i].title)))
                for i in top
            }
            top.sort(key=lambda i: -score[i])
        else:
            score = fused
        return [self._hit(i, query, score[i], rank_l, rank_v) | {"cosine": round(cos[i], 3)} for i in top[:k]]

    def _hit(self, i: int, query: str, score: float, rank_l: dict, rank_v: dict) -> dict:
        s = self.sections[i]
        return {
            "id": s.id, "title": s.title, "policy": s.policy, "score": round(float(score), 4),
            "coverage": round(self.coverage(query, i), 3), "keyword_rank": rank_l.get(i), "vector_rank": rank_v.get(i),
        }


def rewrite(query: str) -> str:
    extra = [GLOSSARY[w] for w in re.findall(r"[a-z]+(?:-[a-z]+)?", query.lower()) if w in GLOSSARY]
    return f"{query} {' '.join(extra)}" if extra else query
