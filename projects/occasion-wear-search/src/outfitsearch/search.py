"""Hybrid ranking: BM25 plus embeddings, then taste, store boost and diversity."""

import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .catalog import Item
from .intent import EXCLUDABLE, Intent, expand, search_phrase

STOP = {
    "a", "an", "the", "for", "to", "in", "on", "of", "and", "or", "my", "i", "is", "it", "with", "that",
    "this", "as", "at", "what", "wear", "something", "when",
}


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in words if w not in STOP]


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.4, b: float = 0.7) -> None:
        self.docs = [Counter(tokens(d)) for d in docs]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.mean = sum(self.lengths) / len(self.lengths)
        seen = Counter(t for d in self.docs for t in d)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in seen.items()}
        self.k1, self.b = k1, b

    def scores(self, query: str) -> np.ndarray:
        out = np.zeros(len(self.docs), dtype=np.float32)
        for term in set(tokens(query)):
            for i, doc in enumerate(self.docs):
                tf = doc.get(term, 0)
                if tf:
                    norm = self.k1 * (1 - self.b + self.b * self.lengths[i] / self.mean)
                    out[i] += self.idf[term] * tf * (self.k1 + 1) / (tf + norm)
        return out


@dataclass(frozen=True)
class Settings:
    meaning: float = 0.6
    taste: float = 0.25
    diversity: float = 0.2
    boost: float = 0.0
    boost_store: str = "Marigold Market"
    occasions: bool = True


def _scale(values: np.ndarray, allowed: list[int]) -> np.ndarray:
    top = max((float(values[i]) for i in allowed), default=0.0)
    low = min((float(values[i]) for i in allowed), default=0.0)
    if top - low <= 1e-9:
        return np.zeros_like(values)
    return np.clip((values - low) / (top - low), 0, 1)


class Index:
    def __init__(self, items: list[Item], embed: Callable[[list[str]], np.ndarray]) -> None:
        self.items = items
        self.by_id = {item.id: i for i, item in enumerate(items)}
        self.embed = embed
        self.vectors = embed([item.text for item in items])
        self.bm25 = BM25([item.text for item in items])

    def allowed(self, intent: Intent) -> list[int]:
        keep = []
        for i, item in enumerate(self.items):
            if intent.category and item.category != intent.category:
                continue
            if intent.max_price and item.price > intent.max_price:
                continue
            if intent.color and item.color != intent.color:
                continue
            text = f"{item.text} {item.title}".lower()
            if any(re.search(EXCLUDABLE[word], text) for word in intent.excluded):
                continue
            keep.append(i)
        return keep

    def affinity(self, history: list[str]) -> tuple[np.ndarray, Counter]:
        rows = [self.by_id[h] for h in history]
        if not rows:
            return np.zeros(len(self.items), dtype=np.float32), Counter()
        profile = self.vectors[rows].mean(axis=0)
        return self.vectors @ (profile / np.linalg.norm(profile)), Counter(self.items[i].brand for i in rows)

    def search(self, intent: Intent, settings: Settings, history: list[str], k: int = 6) -> list[dict]:
        allowed = self.allowed(intent)
        if not allowed:
            return []
        phrase = search_phrase(intent)
        if settings.occasions:
            phrase = " ".join([phrase, *expand(phrase)])
        keyword_raw = self.bm25.scores(phrase)
        top = max(float(keyword_raw[i]) for i in allowed)
        keyword = keyword_raw / top if top > 0 else keyword_raw
        meaning = _scale(self.vectors @ self.embed([phrase])[0], allowed)
        similar, brands = self.affinity(history)
        similar = _scale(similar, allowed)

        parts = {}
        for i in allowed:
            item = self.items[i]
            liked = 0.0
            if history:
                liked = 0.6 * float(similar[i]) + 0.4 * min(brands[item.brand] / 2, 1.0)
            parts[i] = {
                "keyword": (1 - settings.meaning) * float(keyword[i]),
                "meaning": settings.meaning * float(meaning[i]),
                "taste": settings.taste * liked,
                "boost": settings.boost if item.store == settings.boost_store else 0.0,
            }

        picked: list[int] = []
        results = []
        pool = set(allowed)
        while pool and len(picked) < k:
            def repeat(i: int) -> float:
                same = sum(self.items[j].brand == self.items[i].brand for j in picked)
                return settings.diversity * 0.5 * same

            best = max(sorted(pool), key=lambda i: sum(parts[i].values()) - repeat(i))
            pool.remove(best)
            penalty = repeat(best)
            picked.append(best)
            item = self.items[best]
            results.append({
                "id": item.id, "title": item.title, "brand": item.brand, "store": item.store,
                "price": item.price, "color": item.color, "category": item.category,
                "description": item.description,
                "score": round(sum(parts[best].values()) - penalty, 3),
                "parts": {**{n: round(v, 3) for n, v in parts[best].items()}, "repeat": round(-penalty, 3)},
            })
        return results

    def complete_the_look(self, lead: dict, intent: Intent, history: list[str]) -> list[dict]:
        wanted = [c for c in ("shoes", "bag", "jewelry") if c != lead["category"]]
        if lead["category"] in ("shoes", "bag", "jewelry"):
            wanted = ["dress", *wanted]
        out = []
        for category in wanted[:3]:
            extra = Intent(query=search_phrase(intent), category=category, excluded=intent.excluded)
            found = self.search(extra, Settings(diversity=0.0), history, k=1)
            out.extend(found)
        return out
