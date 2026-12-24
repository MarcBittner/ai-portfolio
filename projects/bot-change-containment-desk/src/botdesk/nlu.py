"""Intent scoring by nearest example phrase, so every decision can name the phrase that caused it."""
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache

from .models import Design

COMMON = """a al ante con de del el ella en es esta este esto estos estan la las le les lo los me mi mis nos o os para
por pues que se si sin son su sus te tu tus un una unas unos y ya yo hay he ha han fue ser hola buenas buenos dias
tardes noches favor gracias oye oigan disculpa ayuda muy mas como cuando pero porque necesito quiero quisiera puedo
puedes pueden podria tengo tienen hacer hago eso"""
STOP = set(COMMON.split())
CHAT = {"q": "que", "k": "que", "x": "por", "xq": "porque", "pq": "porque", "tmb": "tambien", "d": "de", "nadamas": "",
        "kiero": "quiero", "kg": "kilos", "kgs": "kilos", "kilo": "kilos", "info": "informacion"}


def plain(text: str) -> str:
    low = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in low if not unicodedata.combining(c))


@lru_cache(maxsize=8192)
def words(text: str) -> tuple[str, ...]:
    found = (CHAT.get(w, w) for w in re.findall(r"[a-z]+", plain(text)))
    return tuple(w for w in found if w)


@lru_cache(maxsize=8192)
def features(text: str) -> dict[str, float]:
    """Whole words carry the meaning; three-letter pieces at half weight forgive typos and endings."""
    out: Counter = Counter()
    for w in words(text):
        if w in STOP:
            continue
        out["w:" + w] += 1
        padded = f"<{w}>"
        for i in range(len(padded) - 2):
            out["c:" + padded[i:i + 3]] += 0.5
    return dict(out)


class Classifier:
    def __init__(self, design: Design):
        self.phrases = [(i.id, p) for i in design.intents for p in i.phrases]
        vectors = [features(p) for _, p in self.phrases]
        seen = Counter(f for v in vectors for f in v)
        self.total = len(vectors)
        self.idf = {f: math.log((self.total + 1) / (n + 0.5)) + 1 for f, n in seen.items()}
        self.index: dict[str, list[tuple[int, float]]] = {}
        for n, v in enumerate(vectors):
            weighted = self._unit(v)
            for f, x in weighted.items():
                self.index.setdefault(f, []).append((n, x))
        self.order = [i.id for i in design.intents]
        self.cache: dict[str, list[dict]] = {}

    def _unit(self, vector: dict[str, float]) -> dict[str, float]:
        unseen = 1.0  # a word no phrase knows says little about which topic it is
        weighted = {f: x * self.idf.get(f, unseen) for f, x in vector.items()}
        size = math.sqrt(sum(x * x for x in weighted.values())) or 1
        return {f: x / size for f, x in weighted.items()}

    def rank(self, text: str) -> list[dict]:
        """Every intent, best first, with its closest phrase and the words both share."""
        if text in self.cache:
            return self.cache[text]
        totals = [0.0] * self.total
        for f, x in self._unit(features(text)).items():
            for n, y in self.index.get(f, ()):
                totals[n] += x * y
        best: dict[str, tuple[float, str]] = {i: (0.0, "") for i in self.order}
        for (intent, phrase), score in zip(self.phrases, totals, strict=True):
            if score > best[intent][0]:
                best[intent] = (score, phrase)
        mine = set(words(text)) - STOP
        out = [{"intent": i, "score": round(min(s, 1.0), 4), "phrase": p,
                "shared": sorted(mine & (set(words(p)) - STOP))} for i, (s, p) in best.items()]
        out.sort(key=lambda r: -r["score"])
        self.cache[text] = out
        return out


def likeness(a: str, b: str) -> float:
    """Plain cosine between two sentences, independent of any design."""
    x, y = features(a), features(b)
    size = math.sqrt(sum(v * v for v in x.values())) * math.sqrt(sum(v * v for v in y.values()))
    return sum(v * y.get(f, 0) for f, v in x.items()) / size if size else 0.0
