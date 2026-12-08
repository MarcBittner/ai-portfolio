import re

_TOKEN = re.compile(r"[a-z0-9]+")
STOP = frozenset({
    "a", "about", "after", "an", "and", "any", "are", "as", "at", "be", "been", "by", "can",
    "did", "do", "does", "for", "from", "had", "has", "have", "how", "i", "if", "in", "into",
    "is", "it", "its", "like", "my", "no", "not", "of", "on", "or", "over", "per", "said", "say", "so",
    "tell", "than", "that", "the", "their", "then", "there", "these", "they", "this", "those",
    "time", "to", "was", "were", "what", "when", "where", "which", "who", "why", "will", "with",
    "you", "your",
})


def stem(t: str) -> str:
    for suf in ("ing", "es", "ed", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            return t[: -len(suf)]
    return t


def content_stems(text: str) -> list[str]:
    return [stem(t) for t in _TOKEN.findall(text.lower()) if t not in STOP]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()
