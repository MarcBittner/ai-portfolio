"""BM25 over one tenant's policy passages. The index is built per tenant, so another plan's text cannot be returned."""
from __future__ import annotations

import math
import re
from collections import Counter

from .data import POLICIES

QUERY = {
    "adherence": "medication adherence proportion of days covered refill",
    "a1c_overdue": "diabetes A1c test twelve months lab visit",
    "mammogram_overdue": "mammogram breast screening 27 months",
    "ed_followup": "emergency department visit primary care follow-up 7 days",
}


def _tok(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


def search(tenant: str, query: str, k: int = 1) -> list[dict]:
    docs = POLICIES[tenant]
    toks = [_tok(text) for _, text in docs]
    avg = sum(map(len, toks)) / len(toks)
    df = Counter(t for d in toks for t in set(d))
    out = []
    for (pid, text), d in zip(docs, toks, strict=True):
        tf = Counter(d)
        score = math.fsum(math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5)) * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg)) for t in set(_tok(query)) if t in tf)
        if score > 0:
            out.append({"id": pid, "text": text, "score": round(score, 3)})
    return sorted(out, key=lambda r: -r["score"])[:k]
