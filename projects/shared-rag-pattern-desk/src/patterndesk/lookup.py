"""The lookup step the teams share or keep: find one passage for a question, or say there is none."""

import math
import re
from collections import Counter
from dataclasses import dataclass

STOP = frozenset(re.findall(r"\w+", """
    a an and any are as at be before by can could do does for from get goes had has have here how i if in into is it
    its me may my no not now of on or our please quickly she so tell than that the their them then there they this to
    today again under up was we were what when where which who will with would you your did
"""))
PAGE_WORDS = 16


@dataclass(frozen=True)
class Hit:
    doc: str | None
    title: str
    passage: str
    match: float
    allowed: bool
    status: str
    floor: int
    tried: str | None


def stem(word: str) -> str:
    for end in ("ing", "ed", "es", "s", "e"):
        if word.endswith(end) and len(word) - len(end) >= 3 and not word.endswith("ss"):
            return word[: -len(end)]
    return word


def terms(text: str) -> tuple[str, ...]:
    return tuple(stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP)


def may_read(doc, reader: str) -> bool:
    return doc.readers.lower() == "all" or reader.lower() in [r.strip().lower() for r in doc.readers.split("/")]


def passages(docs, mode: str):
    out = []
    for d in docs:
        paragraphs = [p.strip() for p in d.text.split("//") if p.strip()]
        texts = [" ".join(" ".join(paragraphs).split()[:PAGE_WORDS])] if mode == "whole" else paragraphs
        out += [(d, t, Counter(terms(f"{d.title} {t}"))) for t in texts]
    return out


class Index:
    def __init__(self, docs, mode: str):
        self.pool = passages(docs, mode)
        self.n = len(self.pool) or 1
        self.df = Counter(t for _, _, bag in self.pool for t in bag)
        self.average = sum(sum(bag.values()) for _, _, bag in self.pool) / self.n or 1

    def weight(self, term: str) -> float:
        return math.log(1 + (self.n - self.df[term] + 0.5) / (self.df[term] + 0.5))


def look_up(docs, question: str, reader: str, settings: dict[str, str], words: dict[str, list[str]],
            index: Index | None = None) -> Hit:
    """BM25 picks the passage. The floor looks at another number: the weighted share of question words it covers."""
    ix = index or Index(docs, settings["passage"])
    asked = list(dict.fromkeys(terms(question)))
    others = {t: [o for w, means in words.items() if stem(w) == t for m in means for o in terms(m)] for t in asked}
    search = {t2: ix.weight(t2) for t in asked for t2 in (t, *others.get(t, [])) if ix.df[t2]}
    total = sum(ix.weight(t) for t in asked)

    best = None
    for doc, text, bag in ix.pool:
        if settings["rights"] == "on" and not may_read(doc, reader):
            continue
        if settings["versions"] == "current" and doc.status != "current":
            continue
        size = 0.25 + 0.75 * sum(bag.values()) / ix.average
        score = sum(w * bag[t] * 2.2 / (bag[t] + 1.2 * size) for t, w in search.items() if bag[t])
        if score and (best is None or score > best[0]):
            best = (score, doc, text, bag)
    floor = int(settings["floor"])
    if best is None:
        return Hit(None, "", "", 0.0, True, "", floor, None)
    _, doc, text, bag = best
    found = sum(ix.weight(t) for t in asked if bag[t] or any(bag[o] for o in others.get(t, [])))
    match = 100 * found / total
    if match < floor:
        return Hit(None, "", "", match, True, "", floor, doc.id)
    return Hit(doc.id, doc.title, text, match, may_read(doc, reader), doc.status, floor, doc.id)


def is_right(hit: Hit, question) -> bool:
    if question.expect is None:
        return hit.doc is None
    return hit.allowed and hit.doc == question.expect and question.contains.lower() in hit.passage.lower()
