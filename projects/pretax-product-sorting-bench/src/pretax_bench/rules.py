"""What code decides about a model's answer: is the quote real, does it go to the larger model, what is the verdict."""

import json
import math
import re

from rank_bm25 import BM25Okapi

PLACES = ("yes", "condition", "no", "person")
MIN_QUOTE_WORDS = 5
_STOP = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "for", "from", "has", "have", "if",
    "in", "into", "is", "it", "its", "may", "more", "no", "not", "of", "on", "or", "our", "out", "so", "than",
    "that", "the", "their", "them", "then", "there", "these", "they", "this", "to", "up", "was", "we", "what",
    "when", "which", "while", "will", "with", "you", "your",
})


def words(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in _STOP or len(w) < 2:
            continue
        # Plural folding only: "supplements" and "supplement" must meet.
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


class Search:
    def __init__(self, passages):
        self.ids = [p["id"] for p in passages]
        self.bm25 = BM25Okapi([words(" ".join((p.get("title", ""), p.get("question", ""), p["text"]))) for p in passages])

    def top(self, query, k=3):
        scores = self.bm25.get_scores(words(query))
        order = sorted(range(len(self.ids)), key=lambda i: (-scores[i], i))
        return [self.ids[i] for i in order[:k]]


def _flat(text):
    for curly, straight in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"')):
        text = text.replace(curly, straight)
    return " ".join(text.split()).strip(' "').rstrip(".").lower()


def quote_found(answer, given, passages):
    """The quoted sentence is word for word in the passage the answer names, and that passage was given to it."""
    pid, quote = answer.get("passage", ""), _flat(answer.get("sentence", ""))
    if pid not in given or len(quote.split()) < MIN_QUOTE_WORDS:
        return False
    p = passages[pid]
    return quote in _flat(p["text"]) or quote in _flat(p.get("question", ""))


def kind_fits(answer, product, passages):
    p = passages.get(answer.get("passage", ""))
    return p is not None and ("all" in p["kinds"] or product["department"] in p["kinds"])


def send_on(first, second, product, given, passages):
    """Why the small model's first answer goes to the larger one. How sure a model says it is plays no part."""
    reasons = []
    if first["place"] != "person":
        if not quote_found(first, given, passages):
            reasons.append("quote")
        elif not kind_fits(first, product, passages):
            reasons.append("kind")
    if first["place"] != second["place"]:
        reasons.append("disagree")
    return reasons


def verdict(answer, given, passages):
    """No passage, no verdict: an answer that cannot point at its sentence goes to a person."""
    if answer["place"] == "person" or quote_found(answer, given, passages):
        return answer["place"]
    return "person"


def parse(raw):
    unreadable = {"place": "person", "passage": "", "sentence": "", "unreadable": True}
    match = re.search(r"\{.*\}", raw or "", re.DOTALL)
    if not match:
        return unreadable
    try:
        data = json.loads(match[0])
    except ValueError:
        return unreadable
    if not isinstance(data, dict) or data.get("place") not in PLACES:
        return unreadable
    return {
        "place": data["place"],
        "passage": str(data.get("passage") or "").strip().strip("[]"),
        "sentence": str(data.get("sentence") or ""),
        "unreadable": False,
    }


def exact_p(only_first, only_second):
    """Two-sided exact sign test on the products one way got right and the other did not."""
    n = only_first + only_second
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(only_first, only_second) + 1)) / 2**n
    return min(1.0, 2 * tail)


def dollars(input_tokens, output_tokens, price):
    return (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000
