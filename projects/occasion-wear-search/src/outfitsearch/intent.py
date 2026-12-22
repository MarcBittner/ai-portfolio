"""Turn a described look, plus follow-ups, into filters and a search phrase."""

import re
from dataclasses import dataclass, field

CATEGORY_WORDS = {
    "dress": ["dress", "dresses", "gown", "sundress"],
    "blazer": ["blazer", "blazers", "jacket"],
    "top": ["top", "blouse", "tee", "shirt", "sweater", "camisole"],
    "trousers": ["trousers", "trouser", "pants", "pant", "jeans"],
    "skirt": ["skirt", "skirts"],
    "shoes": ["shoes", "heels", "sandals", "boots", "sneakers", "loafers", "flats"],
    "bag": ["bag", "bags", "clutch", "tote", "purse"],
    "jewelry": ["earrings", "necklace", "ring", "jewelry", "jewellery"],
    "outerwear": ["coat", "trench", "wrap", "stole", "shawl", "cover my shoulders"],
}
COLORS = ["black", "white", "red", "pink", "blue", "navy", "green", "emerald", "cream", "tan", "gold",
          "silver", "ivory", "blush", "coral", "camel", "grey", "sand", "champagne", "rust"]
# Words a shopper can rule out, and what each one matches in an item's text.
EXCLUDABLE = {
    "heels": r"heel|stiletto|wedge|platform",
    "sequins": r"sequin",
    "lace": r"lace",
    "leather": r"leather",
    "floral": r"floral",
    "satin": r"satin",
    **{c: rf"\b{c}\b" for c in COLORS},
}


# What a stylist hears in a place or occasion, in the words product copy uses.
OCCASIONS = {
    "ibiza": "beach seaside", "beach": "sand ocean seaside", "sea": "beach ocean",
    "wedding": "ceremony vows", "married": "wedding ceremony", "office": "work tailoring",
    "interview": "work polished", "quiet luxury": "understated plain no logo", "gala": "black tie",
    "new year": "sequins party", "clubbing": "night out", "festival": "desert outdoor",
    "tropical": "heat beach breathable", "travelling": "travel days",
}


def expand(phrase: str) -> list[str]:
    return [extra for word, extra in OCCASIONS.items() if _has(phrase, word)]


@dataclass
class Intent:
    query: str
    category: str | None = None
    max_price: int | None = None
    color: str | None = None
    excluded: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    followups: list[str] = field(default_factory=list)


def _has(text: str, word: str) -> bool:
    return re.search(rf"\b{re.escape(word)}\b", text) is not None


def _category(text: str) -> str | None:
    hits = [(m.start(), cat) for cat, words in CATEGORY_WORDS.items() for w in words
            for m in re.finditer(rf"\b{re.escape(w)}\b", text)]
    return min(hits)[1] if hits else None


def parse(query: str, followups: list[str] | None = None, shown_prices: list[int] | None = None) -> Intent:
    intent = Intent(query=query.strip())
    for i, raw in enumerate([query, *(followups or [])]):
        text = raw.lower()
        price = re.search(r"(?:under|below|less than|max)\s*\$?\s*(\d{2,4})", text)
        if price:
            intent.max_price = int(price.group(1))
        elif _has(text, "cheaper") and shown_prices:
            limit = sorted(shown_prices)[(len(shown_prices) - 1) // 2]
            intent.max_price = min(intent.max_price or limit, limit)
            # Written back so that a later refinement keeps this limit and does not lower it again.
            raw = f"{raw}, under ${intent.max_price}"
        for word in EXCLUDABLE:
            if re.search(rf"\b(?:no|not|without|nothing)\s+(?:in\s+)?{word}\b", text):
                intent.excluded.append(word)
                text = re.sub(rf"\b(?:no|not|without|nothing)\s+(?:in\s+)?{word}\b", " ", text)
        for color in COLORS:
            if re.search(rf"\bin\s+{color}\b", text):
                intent.color = color
        if i:
            intent.followups.append(raw)
        category = _category(text)
        if category:
            intent.category = category
        if i and not price and not _has(text, "cheaper"):
            extra = re.sub(rf"\bin\s+(?:{'|'.join(COLORS)})\b", " ", text).strip(" ,.")
            if extra:
                intent.notes.append(extra)
    return intent


def search_phrase(intent: Intent) -> str:
    base = re.sub(r"(?:under|below|less than|max)\s*\$?\s*\d{2,4}", " ", intent.query.lower())
    return " ".join([base, *intent.notes]).strip()
