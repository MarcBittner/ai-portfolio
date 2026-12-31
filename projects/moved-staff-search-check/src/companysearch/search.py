"""Word-match search (BM25) limited to what the index says a person may read."""

import math
import re
from collections import Counter
from functools import lru_cache

from . import acl

SHOWN = 3
STOP = frozenset({
    "a", "an", "and", "are", "at", "be", "by", "do", "does", "for", "from", "has", "have", "how", "i", "in",
    "is", "it", "its", "may", "must", "much", "many", "of", "on", "or", "our", "the", "their", "this", "to",
    "under", "up", "we", "what", "when", "where", "which", "who", "with", "without",
})


def words(text):
    found = re.findall(r"[a-z0-9]+(?:[.,][0-9]+)*", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found if w not in STOP]


def text_of(doc):
    return " ".join([doc["title"] + ".", *doc["sentences"]])


@lru_cache(maxsize=1)
def _ranker(company_key):
    ids, texts = zip(*company_key, strict=True)
    counts = [Counter(words(t)) for t in texts]
    average = sum(c.total() for c in counts) / len(counts)
    seen = Counter(w for c in counts for w in c)
    weight = {w: math.log(1 + (len(counts) - n + 0.5) / (n + 0.5)) for w, n in seen.items()}
    return ids, counts, average, weight


def score(asked, count, average, weight, k1=1.5, b=0.75):
    length = k1 * (1 - b + b * count.total() / average)
    return sum(weight[w] * count[w] * (k1 + 1) / (count[w] + length) for w in asked if w in count)


def find(company, index, person, question):
    """The best matching documents this person may read, best first."""
    ids, counts, average, weight = _ranker(tuple((i, text_of(d)) for i, d in company.documents.items()))
    asked = words(question)
    scored = ((i, score(asked, c, average, weight)) for i, c in zip(ids, counts, strict=True))
    ranked = sorted(scored, key=lambda pair: -pair[1])
    return [i for i, s in ranked if s > 0 and acl.may_read(index[i], person)][:SHOWN]


def best_sentence(doc, question):
    asked = set(words(question))
    return max(doc["sentences"], key=lambda s: len(asked & set(words(s))))
