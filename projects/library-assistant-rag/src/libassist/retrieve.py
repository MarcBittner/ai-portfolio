import math
from collections import Counter
from functools import lru_cache

from libassist.kb import Doc, docs
from libassist.text import content_tokens


class Index:
    def __init__(self, items: tuple[Doc, ...]):
        self.docs = items
        self.tf = [Counter(content_tokens(f"{d.title} {d.title} {d.text}")) for d in items]
        self.lens = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.lens) / len(self.lens)
        self.df: Counter = Counter()
        for t in self.tf:
            self.df.update(t.keys())

    def search(self, query: str, k: int = 3) -> list[dict]:
        qt = set(content_tokens(query))
        words = {t for t in qt if not t[0].isdigit()}
        n = len(self.docs)
        scores = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            for t in qt:
                f = tf.get(t, 0)
                if f:
                    idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                    s += idf * f * 2.5 / (f + 1.5 * (0.25 + 0.75 * self.lens[i] / self.avg))
            scores.append(s)
        order = sorted(range(n), key=lambda i: (-scores[i], i))[:k]
        return [{"id": self.docs[i].id, "title": self.docs[i].title,
                 "category": self.docs[i].category, "score": round(scores[i], 3),
                 "coverage": round(len(words & set(self.tf[i])) / max(1, len(words)), 3)}
                for i in order if scores[i] > 0]


@lru_cache
def index() -> Index:
    return Index(docs())
