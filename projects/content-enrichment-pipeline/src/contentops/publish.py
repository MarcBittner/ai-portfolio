"""Preview per channel and the publish gate. One source document, three projections."""

from __future__ import annotations

import re

from . import schema
from .lake import Entry

CLAIMS = [
    (r"\blifetime\b", "lifetime promise"),
    (r"\bguarantee[sd]?\b", "guarantee"),
    (r"\bbest in the world\b|\b#1\b|\bnumber one\b", "unprovable superlative"),
    (r"\b100\s?%", "absolute percentage"),
    (r"\bnever (fails?|leaks?|breaks?)\b", "absolute durability claim"),
]


def claim_findings(text: str) -> list[str]:
    return [label for pat, label in CLAIMS if re.search(pat, text, re.I)]


def channels(doc: dict) -> dict:
    body = doc["body"].strip()
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    tags = doc.get("tags", [])
    social = (doc.get("summary", "") or doc["title"])[:200]
    hashtags = " ".join("#" + t for t in tags[:3])
    return {
        "web": {"slug": f"/journal/{doc['slug']}", "h1": doc["title"], "meta_title": doc.get("seoTitle", ""),
                "meta_description": doc.get("summary", ""), "paragraphs": paras, "tags": tags},
        "email": {"subject": doc["title"], "preheader": doc.get("summary", ""), "text": body[:600]},
        "social": {"text": (social + " " + hashtags).strip()},
    }


def gate(entry: Entry, approved_by: str) -> list[str]:
    d = entry.draft
    reasons = [f"schema: {e}" for e in schema.validate(d)]
    reasons += [f"{f}: still empty (needs the pipeline or an editor)" for f in schema.missing_for_publish(d)]
    if d.get("tags") and entry.provenance.get("tags", {}).get("source") == "model":
        reasons.append(
            "tags: suggested by the model, an editor must confirm them (a vocabulary check cannot tell right from wrong)"
        )
    for f in ("title", "summary", "body"):
        reasons += [f"claims: {f} has a {c}" for c in claim_findings(str(d.get(f, "")))]
    if not approved_by.strip():
        reasons.append("approval: an editor must approve")
    return reasons
