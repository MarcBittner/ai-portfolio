"""OCR repair and three ways to rank lines: words (BM25), character trigrams, and both fused."""
import math
import re
from collections import Counter

# Repairs seen in faxed text: letter/digit swaps and split abbreviations.
REPAIRS = [(r"(?<=[a-z])I(?![A-Z])", "l"), (r"\bbIood\b", "blood"), (r"\bl(?=nsurance)", "I"), (r"\bwartarin\b", "warfarin"),
           (r"\bSmokin9\b", "Smoking"), (r"\bMem6er\b", "Member"), (r"\be GFR\b", "eGFR"), (r"\bHbAlc\b", "HbA1c"),
           (r"\bA11ergies\b", "Allergies"), (r"(?<=\d)\.l\b", ".1")]


def clean(text: str) -> str:
    for pat, sub in REPAIRS:
        text = re.sub(pat, sub, text)
    return text


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def grams(text: str) -> Counter:
    return Counter(f" {w} "[i:i + 3] for w in words(text) for i in range(len(w)))


def bm25(query: str, texts: list[str]) -> list[float]:
    docs = [words(t) for t in texts]
    avg = sum(map(len, docs)) / max(len(docs), 1) or 1
    q = set(words(query))
    df = {t: sum(t in d for d in docs) for t in q}
    out = []
    for d in docs:
        tf = Counter(d)
        out.append(sum(math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5)) * tf[t] * 2.2
                       / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg)) for t in q if tf[t]))
    return out


def cosine(query: str, texts: list[str]) -> list[float]:
    q = grams(query)
    qn = math.sqrt(sum(v * v for v in q.values())) or 1
    out = []
    for t in texts:
        g = grams(t)
        gn = math.sqrt(sum(v * v for v in g.values())) or 1
        out.append(sum(v * g[k] for k, v in q.items()) / (qn * gn))
    return out


def rank(query: str, texts: list[str], mode: str) -> list[tuple[int, float]]:
    """Indexes of the lines that match at all, best first."""
    runs = []
    if mode in ("words", "hybrid"):
        runs.append(bm25(query, texts))
    if mode in ("trigram", "hybrid"):
        runs.append([s if s > 0.08 else 0.0 for s in cosine(query, texts)])
    total: dict[int, float] = {}
    for scores in runs:
        order = sorted((i for i, s in enumerate(scores) if s > 0), key=lambda i: -scores[i])
        for place, i in enumerate(order):
            total[i] = total.get(i, 0) + (scores[i] if len(runs) == 1 else 1 / (10 + place))
    return sorted(total.items(), key=lambda x: (-x[1], x[0]))
