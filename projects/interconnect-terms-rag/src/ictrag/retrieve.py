"""BM25 over pages, with and without the governance filter."""

import math
import re
from collections import Counter

from .ingest import Page
from .terms import catalog

STOP = {"the", "a", "an", "of", "to", "and", "or", "is", "are", "be", "by", "on", "in", "for", "this", "that", "with", "what", "when", "how", "does", "do", "can", "may", "shall", "if", "it", "its"}


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        out.append(re.sub(r"(?:ation|ate|ion|ing|ed|es|s)$", "", w) if len(w) > 4 else w)
    return out


def search(pages: tuple[Page, ...], query: str, k: int = 3, governed: bool = True) -> list[tuple[float, Page]]:
    docs = catalog(pages)
    bags = [Counter(tokens(p.text)) for p in pages]
    avg = sum(sum(b.values()) for b in bags) / len(bags)
    df = Counter(w for b in bags for w in b)
    scored = []
    for page, bag in zip(pages, bags, strict=True):
        length = sum(bag.values())
        score = 0.0
        for w in set(tokens(query)):
            if bag[w]:
                idf = math.log(1 + (len(bags) - df[w] + 0.5) / (df[w] + 0.5))
                score += idf * bag[w] * 2.2 / (bag[w] + 1.2 * (0.25 + 0.75 * length / avg))
        if not score:
            continue
        meta = docs[page.doc]
        if governed:
            if meta["duplicate_of"] or not meta["executed"]:
                continue
            # Later executed documents of a family outrank the ones they amend.
            score *= 1 + 0.4 * sorted(d["effective"] for d in docs.values()
                                      if d["family"] == meta["family"] and d["executed"]).index(meta["effective"])
        scored.append((score, page))
    scored.sort(key=lambda s: (-s[0], s[1].doc, s[1].number))
    return scored[:k]
