"""Word-match search (BM25, from the rank-bm25 library) limited to what the index says a person may read."""

import re
from functools import lru_cache

from rank_bm25 import BM25Okapi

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
    return ids, BM25Okapi([words(t) for t in texts])


def find(company, index, person, question):
    """The best matching documents this person may read, best first."""
    ids, bm25 = _ranker(tuple((i, text_of(d)) for i, d in company.documents.items()))
    scores = bm25.get_scores(words(question))
    ranked = sorted(zip(ids, scores, strict=True), key=lambda pair: -pair[1])
    return [i for i, score in ranked if score > 0 and acl.may_read(index[i], person)][:SHOWN]


def best_sentence(doc, question):
    asked = set(words(question))
    return max(doc["sentences"], key=lambda s: len(asked & set(words(s))))
