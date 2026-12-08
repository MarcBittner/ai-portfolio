"""Deterministic question -> tool-call plan. Code decides what is called; the model never does."""

import re
from dataclasses import dataclass, field

from signalmcp.corpus import BRANDS

_POST_ID = re.compile(r"\b(microblog|video|forum):[a-z]+\d+\b", re.IGNORECASE)
_DAYS = re.compile(r"(?:last|past)\s+(\d{1,2})\s+days?|(\d{1,2})[- ]day", re.IGNORECASE)
_STATUS = ("ingest", "pipeline", "fresh", "dead letter", "dead-letter", "duplicate",
           "rejected", "feed health")
_COMPARE = ("compare", " vs", "versus", "share of voice", "which brand", "all brands")
_TREND = ("trend", "spike", "changed", "change", "why", "volume", "sentiment",
          "happening", "going on", "today", "yesterday", "buzz", "talking")
_POSTS = ("posts", "examples", "show me", "complaints", "mentions", "what are people")


@dataclass
class Step:
    tool: str
    args: dict


@dataclass
class Plan:
    steps: list[Step] = field(default_factory=list)
    brand: str | None = None
    days: int = 7
    abstain: str | None = None


def find_brands(question: str) -> list[str]:
    low = question.lower()
    return [b for b in BRANDS if b.lower() in low or b.split()[0].lower() in low]


def find_days(question: str) -> int:
    low = question.lower()
    m = _DAYS.search(low)
    if m:
        return max(1, min(14, int(m.group(1) or m.group(2))))
    if "today" in low or "yesterday" in low or "24 hours" in low:
        return 2 if "yesterday" in low else 1
    if "two weeks" in low or "fortnight" in low:
        return 14
    return 7


def plan(question: str) -> Plan:
    low = " " + question.lower()
    brands, days = find_brands(question), find_days(question)
    out = Plan(days=days, brand=brands[0] if len(brands) == 1 else None)
    pid = _POST_ID.search(question)
    if pid:
        out.steps.append(Step("get_post", {"post_id": pid.group(0).lower()}))
    elif any(k in low for k in _STATUS):
        out.steps.append(Step("ingest_status", {}))
    elif len(brands) > 1 or any(k in low for k in _COMPARE):
        out.steps.append(Step("compare_brands", {"days": days}))
    elif len(brands) == 1 and any(k in low for k in _POSTS):
        out.steps.append(Step("search_posts", {"brand": brands[0], "days": days, "limit": 5}))
    elif len(brands) == 1 and any(k in low for k in _TREND):
        out.steps.append(Step("topic_trend", {"brand": brands[0], "days": days}))
    elif not brands and re.search(r"\b(brand|company|product)\b", low):
        out.abstain = "I could not tell which tracked brand you mean: " + ", ".join(BRANDS)
    else:
        out.abstain = ("I only answer from the ingested posts about " + ", ".join(BRANDS)
                       + ". Ask about a trend, a comparison, example posts or pipeline status.")
    return out


def follow_up(step: Step, result: dict, days: int) -> Step | None:
    """After a trend with a spike, fetch evidence for the top hashtag over the spike window."""
    if step.tool != "topic_trend" or not result.get("top_tags"):
        return None
    window = 2 if result.get("spike_days") else days
    args = {"brand": step.args["brand"], "query": result["top_tags"][0],
            "days": window, "limit": 3}
    if result.get("net_sentiment", 0) < 0:
        args["tone"] = "negative"
    return Step("search_posts", args)
