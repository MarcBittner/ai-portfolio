"""Shared context: entries, BM25 search and the filter that runs before anything is stored."""
import datetime as dt
import math
import re

K1, B, MIN_SCORE = 1.5, 0.75, 1.0
STOP = set(["a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "is", "it", "its", "not", "of", "on", "or", "so", "the", "this", "to", "too", "was", "when", "with"])
CUSTOMERS = ["Dana Okafor", "Luis Brandt", "Priya Sandhu"]

PATTERNS = [
    ("secret", r"(?i)\b(?:sk|pk|rk)_(?:live|test)_[\w-]+|\bAKIA[0-9A-Z]{8,}\b|\bgh[pousr]_\w{8,}|(?:password|passwd|token|secret)\s*[:=]\s*\S+"),
    ("email address", r"[\w.+-]+@[\w-]+\.[\w.-]*\w"),
    ("card or account number", r"\b(?:\d[ -]?){13,19}\b"),
    ("social security number", r"\b\d{3}-\d{2}-\d{4}\b"),
    ("phone number", r"(?:\+?1[ .-]?)?(?:\(\d{3}\)[ .-]?|\b\d{3}[ .-])?\b\d{3}[ .-]\d{4}\b"),
    ("street address", r"\b\d{1,5} [A-Z][a-z]+ (?:Street|St|Court|Ct|Avenue|Ave|Road|Rd|Lane|Drive)\b\.?"),
    ("customer name", "|".join(CUSTOMERS)),
]


def scrub(text):
    removed = []
    for kind, pattern in PATTERNS:
        def take(m, kind=kind):
            removed.append({"kind": kind, "text": m.group(0)})
            return f"[{kind} removed]"
        text = re.sub(pattern, take, text)
    return text, removed


def today():
    return dt.date.today()


def entry(eid, title, text, scope, instruction, source, owner="Platform team", days=90):
    return {"id": eid, "title": title, "text": text, "scope": scope, "instruction": instruction, "source": source, "owner": owner,
            "created": today().isoformat(), "ends": (today() + dt.timedelta(days)).isoformat(), "enabled": True}


def seed():
    return [
        entry("S1", "Staging smoke test", "After a staging deploy, open the home page and the order page and watch errors for ten minutes.", "all", None, "made-up runbook"),
        entry("S2", "Branch names", "Name a branch after the work item so the audit trail can be followed.", "all", None, "made-up team note"),
        entry("S3", "Speed test copy", "Speed claims on an offer page say typical speed, never guaranteed speed.", "pricing", None, "made-up brand note"),
    ]


def words(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def search(entries, query, area):
    docs = [words(e["title"] + " " + e["text"]) for e in entries]
    mean = sum(map(len, docs)) / len(docs) if docs else 1
    out = []
    for e, d in zip(entries, docs, strict=True):
        score = 0.0
        for w in set(words(query)):
            n = sum(w in other for other in docs)
            tf = d.count(w)
            if tf:
                score += math.log(1 + (len(docs) - n + 0.5) / (n + 0.5)) * tf * (K1 + 1) / (tf + K1 * (1 - B + B * len(d) / mean))
        why = ("switched off" if not e["enabled"] else f"past its end date {e['ends']}" if e["ends"] < today().isoformat()
               else f"scope is {e['scope']}, item is {area}" if e["scope"] not in ("all", area) else "score too low" if score < MIN_SCORE else "")
        out.append({"id": e["id"], "title": e["title"], "score": round(score, 2), "used": not why, "why_not": why, "instruction": e["instruction"]})
    return sorted(out, key=lambda r: -r["score"])
