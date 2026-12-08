import math
import re
from collections import Counter

_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
_SENT = re.compile(r"(?<=[.!?])\s+")

STOP = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from",
    "how", "i", "in", "is", "it", "its", "my", "of", "on", "or", "that", "the", "their",
    "they", "this", "to", "was", "what", "when", "where", "which", "who", "why", "will",
    "with", "you", "your", "if", "so", "than", "then", "there", "these", "those",
    "been", "has", "have", "had", "not", "no", "per",
})


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def content_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOP]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text.strip()) if s.strip()]


def token_f1(pred: str, gold: str) -> float:
    p, g = Counter(tokens(pred)), Counter(tokens(gold))
    common = sum((p & g).values())
    if not common:
        return 0.0
    prec, rec = common / sum(p.values()), common / sum(g.values())
    return 2 * prec * rec / (prec + rec)


def est_tokens(text: str) -> int:
    return max(1, math.ceil(len(text.split()) * 1.33))
