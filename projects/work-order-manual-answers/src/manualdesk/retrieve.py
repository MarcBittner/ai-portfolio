"""Word search (BM25) over the manual pages. Only the newest revision of a page is ever searched."""
from __future__ import annotations

import math
import re
from collections import Counter

STOP = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "is", "are", "was", "it", "its", "be", "this",
    "that", "with", "for", "at", "as", "by", "from", "not", "no", "we", "our", "you", "your", "how", "what",
    "when", "where", "do", "does", "must", "before", "after", "any", "every", "each", "can", "if", "into", "out",
}
MIN_SCORE = 2.5
MIN_TERMS = 2
TOP = 2


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        for suffix in ("ing", "ed", "es", "s"):
            if len(w) > 4 and w.endswith(suffix):
                w = w[: -len(suffix)]
                break
        if len(w) > 3 and w.endswith("e"):
            w = w[:-1]
        out.append(w)
    return out


def newest(pages):
    best = {}
    for p in pages:
        if p.number not in best or p.revised > best[p.number].revised:
            best[p.number] = p
    return [best[n] for n in sorted(best)]


def _doc(page) -> list[str]:
    return tokens(f"{page.title} {page.text}")


def search(query: str, pages, catalog, top: int = TOP) -> list:
    """Word weights come from the whole catalog, so taking a page out never re-ranks the others."""
    docs = [_doc(p) for p in catalog]
    average = sum(map(len, docs)) / len(docs)
    seen = Counter(t for d in docs for t in set(d))
    wanted = set(tokens(query))
    scored = []
    for page in newest(pages):
        words = _doc(page)
        counts = Counter(words)
        hits = wanted & counts.keys()
        score = sum(
            math.log(1 + (len(docs) - seen[t] + 0.5) / (seen[t] + 0.5))
            * counts[t] * 2.2 / (counts[t] + 1.2 * (0.25 + 0.75 * len(words) / average))
            for t in hits
        )
        if len(hits) >= MIN_TERMS and score >= MIN_SCORE:
            scored.append((-score, page.number, page))
    return [page for *_, page in sorted(scored)[:top]]
