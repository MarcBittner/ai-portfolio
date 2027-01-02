"""Plain word search with BM25 over pages that code has already narrowed to this machine."""

import math
import re
from collections import Counter


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def applicable(pages, machine, controller):
    return [
        p for p in pages
        if p.machine_type == machine.machine_type
        and p.serial_from <= machine.number <= p.serial_to
        and p.controller == controller
        and p.open
    ]


def rank(pages, query, k, k1=1.5, b=0.75):
    docs = [Counter(words(p.title + " " + " ".join(p.sentences))) for p in pages]
    if not docs:
        return []
    mean = sum(sum(d.values()) for d in docs) / len(docs)
    seen_in = Counter(w for d in docs for w in d)
    scored = []
    for page, doc in zip(pages, docs, strict=True):
        length = sum(doc.values())
        score = sum(
            math.log(1 + (len(docs) - seen_in[w] + 0.5) / (seen_in[w] + 0.5))
            * doc[w] * (k1 + 1) / (doc[w] + k1 * (1 - b + b * length / mean))
            for w in set(words(query)) if doc[w]
        )
        scored.append((-score, page.page_id, page))
    return [page for _, _, page in sorted(scored)[:k]]
