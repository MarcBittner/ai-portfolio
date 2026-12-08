"""Retrieval over a customer's tickets and call notes (hash embeddings, no model) and the
risk list derived from it. Every risk cites the note ids it came from."""

import hashlib
import math
import re
from collections import Counter

from waf.data import CUSTOMERS

DIM = 4096
THRESHOLD = 0.2
_STOP = {
    "the", "a", "an", "of", "to", "and", "or", "in", "on", "is", "are", "was", "were", "for",
    "it", "its", "that", "this", "with", "by", "as", "at", "be", "from", "has", "have", "had",
    "will", "must", "so", "not", "no", "every", "any",
}

RISKS = {
    "rate_limit": ("Target API rate limit: queue and back off instead of dropping events.",
                   "high", "us"),
    "duplicates": ("Duplicate deliveries: write idempotently on the event id.",
                   "high", "us"),
    "pii": ("Personal data in payloads: mask before logging or paging.", "medium",
            "customer IT"),
    "approval": ("A human approval step exists: do not automate past it.", "medium",
                 "customer owner"),
    "maintenance": ("Target is locked in a maintenance window: hold and replay.",
                    "low", "customer IT"),
    "schema_drift": ("Sender changed the payload shape: validate against live samples, "
                     "not only the documented ones.", "high", "us"),
}
_QUERIES = {
    "rate_limit": "rate limit quota throttles throttled requests per minute calls per "
                  "minute 429 blocked burst",
    "duplicates": "duplicate twice retries retry idempotent double charged same event again",
    "pii": "personal data names addresses emails phone numbers privacy masked legal",
    "approval": "approve approval sign off must approve before posted manager",
    "maintenance": "maintenance window locked nightly downtime outage hours utc",
    "schema_drift": "payload changed shape update nested renamed field moved format",
}


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP]


def embed(text: str) -> dict[int, float]:
    counts = Counter(int(hashlib.md5(t.encode()).hexdigest(), 16) % DIM
                     for t in _tokens(text))
    norm = math.sqrt(sum(v * v for v in counts.values())) or 1.0
    return {k: v / norm for k, v in counts.items()}


def cosine(a: dict[int, float], b: dict[int, float]) -> float:
    return sum(v * b.get(k, 0.0) for k, v in a.items())


def search(cid: str, query: str, k: int = 3) -> list[dict]:
    q = embed(query)
    scored = [(cosine(q, embed(n["text"])), n) for n in CUSTOMERS[cid]["notes"]]
    scored.sort(key=lambda x: -x[0])
    return [{"id": n["id"], "kind": n["kind"], "score": round(s, 3), "text": n["text"]}
            for s, n in scored[:k] if s > 0]


def risks(cid: str) -> list[dict]:
    out = []
    for cat, (text, severity, owner) in RISKS.items():
        hits = [h for h in search(cid, _QUERIES[cat], k=5) if h["score"] >= THRESHOLD]
        if hits:
            out.append({"category": cat, "risk": text, "severity": severity, "owner": owner,
                        "sources": [{"id": h["id"], "score": h["score"],
                                     "quote": h["text"]} for h in hits]})
    return out
