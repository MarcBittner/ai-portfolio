"""Today's keyword ranking, the meaning ranking, both together, and the split of a gap."""

import json
import math
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .keyword import Field
from .text import words

DATA = Path(__file__).parent / "data"
TODAY = {"meaning": 0, "name_boost": 0, "synonyms": {}, "stopwords": [], "stem": True,
         "k1": 1.2, "b": 0.75}
DEPTH = 50
SHOWN = 5


def read(name):
    with open(DATA / name, encoding="utf-8") as f:
        return json.load(f)


def best(scores, n):
    return dict(sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:n])


def rescale(scores):
    """min_max as OpenSearch documents it: 0 becomes 0.001, a lone or flat list gets 1.0."""
    if not scores:
        return {}
    low, high = min(scores.values()), max(scores.values())
    if high == low:
        return dict.fromkeys(scores, 1.0)
    return {k: max((s - low) / (high - low), 0.0) or 0.001 for k, s in scores.items()}


def combine(keyword, meaning, weight):
    """arithmetic_mean of the two rescaled lists; weights add up to 1, missing counts as 0."""
    nk, nm = rescale(best(keyword, DEPTH)), rescale(best(meaning, DEPTH))
    return {k: (1 - weight) * nk.get(k, 0.0) + weight * nm.get(k, 0.0) for k in {**nk, **nm}}


class Shop:
    def __init__(self, catalog, searches, vectors):
        self.products = {p["id"]: p for p in catalog}
        self.searches = searches
        self.word_vectors = vectors["words"]
        self.product_vectors = vectors["products"]
        self._field = lru_cache(maxsize=None)(self._build_field)
        self.meaning = lru_cache(maxsize=600)(self._meaning)

    @classmethod
    def load(cls):
        return cls(read("catalog.json"), read("searches.json"), read("vectors.json"))

    def _build_field(self, name_only, cut_plurals, stop):
        return Field({
            pid: words(p["name"] if name_only else f"{p['name']} {p['text']}", cut_plurals, stop)
            for pid, p in self.products.items()
        })

    def keyword(self, query, config):
        """Per product, the score each typed word gave it."""
        c = TODAY | config
        stop = frozenset(c["stopwords"])
        fields = [(self._field(False, c["stem"], stop), 1)]
        if c["name_boost"]:
            fields.append((self._field(True, c["stem"], stop), c["name_boost"]))
        parts = {}
        for typed in words(query, False, stop):
            shown = typed
            for term in [typed, *c["synonyms"].get(typed, [])]:
                for word in words(term, c["stem"]):
                    for field, boost in fields:
                        for pid, s in field.score(word, c["k1"], c["b"]).items():
                            row = parts.setdefault(pid, {})
                            row[shown] = row.get(shown, 0.0) + boost * s
        return parts

    def _meaning(self, query):
        """The search's vector is the sum of its word vectors, so the cosine splits by word."""
        typed = Counter(w for w in words(query) if w in self.word_vectors)
        if not typed:
            return {}
        vecs = {w: [n * x for x in self.word_vectors[w]] for w, n in typed.items()}
        total = [sum(col) for col in zip(*vecs.values(), strict=True)]
        norm = math.sqrt(sum(x * x for x in total))
        if not norm:
            return {}
        return {
            pid: {w: math.sumprod(v, d) / norm if hasattr(math, "sumprod")
                  else sum(a * b for a, b in zip(v, d, strict=True)) / norm
                  for w, v in vecs.items()}
            for pid, d in self.product_vectors.items()
        }

    def rank(self, query, config):
        weight = (TODAY | config)["meaning"] / 100
        kparts, mparts = self.keyword(query, config), self.meaning(query)
        kraw = best({p: sum(v.values()) for p, v in kparts.items()}, DEPTH)
        mraw = best({p: sum(v.values()) for p, v in mparts.items()}, DEPTH)
        scores = combine(kraw, mraw, weight)
        return {
            "query": query,
            "weight": weight,
            "keyword": list(kraw)[:SHOWN],
            "meaning": list(mraw)[:SHOWN],
            "both": list(best({p: s for p, s in scores.items() if s > 0}, SHOWN)),
            "scores": scores,
            "raw": {"keyword": kraw, "meaning": mraw},
            "norm": {"keyword": rescale(kraw), "meaning": rescale(mraw)},
            "parts": {"keyword": kparts, "meaning": mparts},
        }

    def split(self, r, a, b):
        """Parts that add up to score(a) - score(b)."""
        out = []
        for name, weight in (("keyword", 1 - r["weight"]), ("meaning", r["weight"])):
            raw, norm, parts = r["raw"][name], r["norm"][name], r["parts"][name]
            gap = weight * (norm.get(a, 0.0) - norm.get(b, 0.0))
            note = None
            if a not in raw or b not in raw:
                note = "missing"
            else:
                low, high = min(raw.values()), max(raw.values())
                if high == low or low in (raw[a], raw[b]):
                    note = "floor"
            if note:
                if gap or note == "missing":
                    out.append({"list": name, "word": None, "note": note, "value": gap,
                                "missing": [p for p in (a, b) if p not in raw]})
                continue
            for word in {**parts[a], **parts[b]}:
                value = weight * (parts[a].get(word, 0.0) - parts[b].get(word, 0.0)) / (high - low)
                out.append({"list": name, "word": word, "note": None, "value": value})
        return out
