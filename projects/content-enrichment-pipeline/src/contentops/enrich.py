"""The webhook subscriber. A mutation event arrives, code decides what is missing, the model is asked only
where rules cannot answer, and every written field records who wrote it."""

from __future__ import annotations

import re

from . import llm
from .lake import Lake
from .schema import ENRICHED

KEYWORDS = {
    "waterproof": ["waterproof", "seam", "membrane", "hydrostatic", "rain", "dwr"],
    "insulation": ["insulat", "down fill", "synthetic fill", "warmth", "loft"],
    "hiking": ["hike", "hiking", "trail", "summit"],
    "camping": ["camp", "tent", "campsite", "stove"],
    "repair": ["repair", "patch", "stitch", "reproof", "re-waterproof", "mend"],
    "recycling": ["recycl", "take-back", "reclaimed", "second life"],
    "sizing": ["sizing", "size chart", "fit guide", "half size"],
    "winter": ["winter", "snow", "frost", "below freezing"],
    "footwear": ["boot", "shoe", "outsole", "lacing", "insole"],
    "packs": ["backpack", "daypack", "pack", "harness", "hip belt"],
}
SUBSCRIPTION = {"name": "enrich-new-and-edited", "on": ["create", "update"], "type": "article",
                "skip_sources": ["pipeline"], "when": "any of tags, summary, seoTitle is empty"}


def rule_tags(text: str, limit: int = 3) -> list[str]:
    t = text.lower()
    scores = {}
    for tag, words in KEYWORDS.items():
        n = sum(len(re.findall(r"\b" + re.escape(w), t)) for w in words)
        if n:
            scores[tag] = n
    return [k for k, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


def seo_title(title: str, limit: int = 60) -> str:
    if len(title) <= limit:
        return title
    cut = title[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,:-")
    return cut + "…"


def extractive_summary(body: str, limit: int = 240) -> str:
    first = re.split(r"(?<=[.!?])\s", body.strip())[0]
    return first if len(first) <= limit else first[: limit - 1].rsplit(" ", 1)[0] + "…"


def _article_text(d: dict) -> str:
    return f"{d['title']}. {d['body']}"


def run(lake: Lake, event: dict, use_model: bool = True, visitor: str = "") -> dict:
    """Handle one webhook delivery; returns a trace the page shows step by step."""
    trace = {"event": event, "steps": [], "skipped": None}
    if event["source"] in SUBSCRIPTION["skip_sources"]:
        trace["skipped"] = "event came from the pipeline's own write (loop guard)"
        return trace
    doc = lake.get(event["id"]).draft
    patch: dict = {}
    prov: dict = {}
    todo = [f for f in ENRICHED if not doc.get(f)]
    if not todo:
        trace["skipped"] = "nothing to enrich: tags, summary and seoTitle are all filled in by the editor"
        return trace
    model_on = use_model and llm.enabled()
    text = _article_text(doc)

    if "tags" in todo:
        tags = rule_tags(text)
        if tags:
            patch["tags"], prov["tags"] = tags, {"source": "rule", "tier": "", "label": "keyword rules"}
            trace["steps"].append({"field": "tags", "source": "rule", "value": tags, "note": "keyword rules matched"})
        elif model_on:
            try:
                reply, tier, label = llm.call(llm.TAG_SYSTEM, text[:700], 6, visitor)
                tag = None if tier == "offline" else llm.one_tag(reply)
            except Exception as exc:
                tag, tier, label = None, "", f"gateway unreachable ({type(exc).__name__})"
            if tag:
                patch["tags"], prov["tags"] = [tag], {"source": "model", "tier": tier, "label": label}
                trace["steps"].append({"field": "tags", "source": "model", "value": [tag], "tier": tier, "label": label,
                                       "note": "rules found nothing; the model's one word is in the vocabulary"})
            else:
                trace["steps"].append({"field": "tags", "source": "none", "value": [], "tier": tier, "label": label,
                                       "note": "rules found nothing and the model gave no usable tag: left for an editor"})
        else:
            trace["steps"].append({"field": "tags", "source": "none", "value": [],
                                   "note": "rules found nothing and the model is off: left for an editor"})

    if "summary" in todo:
        fallback = extractive_summary(doc["body"])
        value, src, tier, label, note = fallback, "extract", "", "first sentence of the body", "extractive fallback"
        if model_on:
            try:
                reply, tier, label = llm.call(llm.SUMMARY_SYSTEM, text[:900], 70, visitor)
                if tier != "offline" and llm.grounded(reply, text):
                    value, src, note = reply, "model", "model sentence, every number found in the article"
                else:
                    why = "offline tier" if tier == "offline" else "stated a number not in the article or too long"
                    note = f"model reply rejected ({why}); extractive fallback used"
            except Exception as exc:
                tier, label, note = "", f"gateway unreachable ({type(exc).__name__})", "extractive fallback"
        patch["summary"], prov["summary"] = value, {"source": src, "tier": tier, "label": label}
        trace["steps"].append({"field": "summary", "source": src, "value": value, "tier": tier, "label": label, "note": note})

    if "seoTitle" in todo:
        v = seo_title(doc["title"])
        patch["seoTitle"], prov["seoTitle"] = v, {"source": "rule", "tier": "", "label": "title trimmed at a word boundary"}
        trace["steps"].append({"field": "seoTitle", "source": "rule", "value": v, "note": "title trimmed at a word boundary"})

    if patch:
        write = lake.patch(event["id"], patch, source="pipeline", provenance=prov)
        trace["write"] = write
    return trace
