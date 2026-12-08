import re

_TOKEN = re.compile(r"[a-z0-9]+(?:[.:][0-9]+)?")
_SENT = re.compile(r"(?<=[.!?])\s+")
NUMBER = re.compile(r"\d+(?:[.:]\d+)?")

STOP = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can",
    "do", "does", "for", "from", "how", "i", "in", "is", "it",
    "its", "my", "of", "on", "or", "that", "the", "their", "they",
    "this", "to", "was", "what", "when", "where", "which", "who", "why",
    "will", "with", "you", "your", "if", "so", "than", "then", "there",
    "these", "those", "been", "has", "have", "had", "not", "no", "per",
    "me", "us", "we", "please", "tell", "get", "much", "many", "long",
})

SYNONYMS = {"paperback": "book", "novel": "book", "movie": "video", "film": "video",
            "toddler": "child", "kid": "child", "bestseller": "popular",
            "late": "overdue", "fee": "fine", "charged": "bill", "phone": "device",
            "keep": "circulate", "stop": "block", "trustworthy": "evaluate",
            "reliable": "evaluate", "credible": "evaluate", "owe": "fine"}


def stem(t: str) -> str:
    t = SYNONYMS.get(t, t)
    for suf in ("ment", "ing", "ed", "es", "s"):
        if len(t) > 4 and t.endswith(suf):
            t = t[: -len(suf)]
            break
    t = SYNONYMS.get(t, t)
    return t[:-1] if len(t) > 3 and t.endswith("e") else t


def content_tokens(text: str) -> list[str]:
    return [stem(t) for t in _TOKEN.findall(text.lower()) if t not in STOP]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text.strip()) if s.strip()]


def norm_number(s: str) -> str:
    if ":" in s:
        return s
    return f"{float(s):g}"


def numbers(text: str) -> set[str]:
    return {norm_number(n) for n in NUMBER.findall(text)}
