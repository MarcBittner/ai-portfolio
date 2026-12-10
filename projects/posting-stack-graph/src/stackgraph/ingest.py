"""Quality checks on an incoming batch. A failing batch is held back and the alert says what to do."""

from __future__ import annotations

import random

from .data import STACKS, make_post
from .extract import technologies

EXPECTED = 400
SCENARIOS = {
    "healthy": "A normal daily batch",
    "empty_bodies": "The source changed its page layout and descriptions come back empty",
    "volume_drop": "The source starts rate limiting after a few pages",
    "duplicates": "Pagination breaks and repeats the first page",
}


def batch(scenario: str, seed: int = 3) -> list[str]:
    rng = random.Random(seed)
    posts = [f"Posting {i}. {make_post(rng, rng.choice(STACKS), None)}" for i in range(EXPECTED)]
    if scenario == "empty_bodies":
        return [p if i % 5 == 0 else "Apply now." for i, p in enumerate(posts)]
    if scenario == "volume_drop":
        return posts[:60]
    if scenario == "duplicates":
        return (posts[:25] * 16)[:EXPECTED]
    return posts


def check(posts: list[str]) -> dict:
    n = max(len(posts), 1)
    with_tech = sum(1 for p in posts if technologies(p)[0]) / n
    unique = len(set(posts)) / n
    checks = [
        {"name": "Volume", "value": f"{len(posts)} posts", "rule": f"at least {EXPECTED // 2}", "ok": len(posts) >= EXPECTED // 2,
         "action": "Check the fetch log for 429 responses, lower the request rate, then re-run this source."},
        {"name": "Extraction yield", "value": f"{with_tech:.0%} name a technology", "rule": "at least 70%", "ok": with_tech >= 0.7,
         "action": "Open one raw page and compare it with the parser's selector. Fix the selector, then replay the batch."},
        {"name": "Unique posts", "value": f"{unique:.0%} unique", "rule": "at least 90%", "ok": unique >= 0.9,
         "action": "Check the pagination cursor. De-duplicate by content hash before replaying."},
    ]
    return {"published": all(c["ok"] for c in checks), "checks": checks}


def run(scenario: str) -> dict:
    return {"scenario": scenario, "description": SCENARIOS[scenario], **check(batch(scenario))}
