import re
from difflib import SequenceMatcher

from .catalog import BY_SKU, CATALOG, OPERATORS, Item

SYNONYMS = {
    "mozz": "mozzarella", "mozzerella": "mozzarella", "parm": "parmesan", "evoo": "olive",
    "taters": "potato", "spuds": "potato", "tomatoe": "tomato", "chix": "chicken",
    "burger": "beef", "fryer": "fryer", "oil": "oil", "pep": "pepperoni", "napkin": "napkins",
    "box": "boxes", "tomatos": "tomato", "cheez": "cheese",
}
STOP = {"of", "the", "a", "an", "and", "for", "case", "cases", "cs", "some", "more", "need", "i",
        "we", "to", "please", "lb", "lbs", "in", "with"}


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9#]+", text.lower()):
        if w in STOP:
            continue
        w = SYNONYMS.get(w, w)
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def _word_score(q: str, w: str) -> float:
    if q == w:
        return 1.0
    if len(q) >= 3 and (w.startswith(q) or q.startswith(w)):
        return 0.85
    if len(q) >= 4:
        r = SequenceMatcher(None, q, w).ratio()
        if r >= 0.8:
            return 0.7 * r
    return 0.0


def score(query_tokens: list[str], item: Item) -> float:
    if not query_tokens:
        return 0.0
    hay = tokens(" ".join((item.name, item.category, *item.words)))
    total = 0.0
    for q in query_tokens:
        total += max((_word_score(q, w) for w in hay), default=0.0)
    return total / len(query_tokens)


def search(query: str, operator: str | None = None, limit: int = 8) -> list[dict]:
    q = tokens(query)
    ordered = set(OPERATORS.get(operator or "", {}).get("guide", {}))
    hits = []
    for item in CATALOG:
        s = score(q, item)
        if s < 0.5:
            continue
        on_guide = item.sku in ordered
        hits.append({"sku": item.sku, "name": item.name, "category": item.category,
                     "pack": item.pack, "case_cents": item.case_cents,
                     "score": round(s + (0.05 if on_guide else 0), 3), "on_guide": on_guide})
    hits.sort(key=lambda h: (-h["score"], h["name"]))
    return hits[:limit]


def candidates(query: str, operator: str | None = None, limit: int = 4) -> list[Item]:
    return [BY_SKU[h["sku"]] for h in search(query, operator, limit)]
