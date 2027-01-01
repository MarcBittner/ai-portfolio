"""Plain word search over the approved passages (BM25), for a question no model has answered."""

import math
import re
from collections import Counter

from . import corpus

STOP = set(
    "a an and are as at be been both but by can do does each for from has have how i if in is it its may my of on "
    "one or should so than that the their them then there these they this to two under use used what when where "
    "which who why will with without would you add code codes coded coding report reported assign assigned "
    "patient".split()
)
K1, B = 1.4, 0.6
# Below this share of the question's weighted words, the text is said not to answer it.
MIN_COVERAGE = 0.5
# A rule and the passage that departs from it: (rule, exception, word the question must carry).
PAIRS = [("I.B.13", "I.C.7.a.2", "glaucoma"), ("I.B.7", "I.B.9", "combination")]


def words(text):
    out = []
    for word in re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text.lower()):
        if word not in STOP:
            out.append(re.sub(r"(ing|ed|es|s)$", "", word) if len(word) > 4 else word)
    return out


DOCS = {i: Counter(words(f"{s['title']} {s['title']} {s['text']}")) for i, s in corpus.SECTIONS.items()}
AVERAGE = sum(sum(d.values()) for d in DOCS.values()) / len(DOCS)
TITLES = {i: set(words(s["title"])) for i, s in corpus.SECTIONS.items()}


def idf(word):
    n = sum(word in d for d in DOCS.values())
    return math.log(1 + (len(DOCS) - n + 0.5) / (n + 0.5))


def score(query, doc):
    size = sum(doc.values())
    return sum(idf(w) * doc[w] * (K1 + 1) / (doc[w] + K1 * (1 - B + B * size / AVERAGE)) for w in query if w in doc)


def best_sentences(section, query):
    parts = corpus.sentences(corpus.SECTIONS[section]["text"])
    ranked = sorted(parts, key=lambda p: -sum(idf(w) for w in set(words(p)) & query))
    long_enough = [p for p in ranked if len(p) >= corpus.MIN_QUOTE]
    return long_enough[0] if long_enough else corpus.SECTIONS[section]["text"]


def search(question):
    query = set(words(question))
    if not query:
        return None
    top = max(DOCS, key=lambda i: score(query, DOCS[i]) + sum(idf(w) for w in query & TITLES[i]))
    covered = sum(idf(w) for w in query if w in DOCS[top]) / sum(idf(w) for w in query)
    if covered < MIN_COVERAGE:
        return None
    sections = [top]
    for rule, exception, word in PAIRS:
        if top in (rule, exception) and word in question.lower():
            sections.append(exception if top == rule else rule)
    return [{"section": s, "quote": best_sentences(s, query)} for s in sections]
