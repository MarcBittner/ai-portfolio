"""A model drafts the architecture note and the classification; code checks both."""

from __future__ import annotations

import re

from . import llm
from .bench import WORKLOADS
from .place import evidence_numbers

NUM = re.compile(r"(?<![A-Za-z])\d+(?:\.\d+)?")
SYSTEM = ("You are a data architect. Write one short sentence per workload in the table: its tier "
          "and its p95 in ms, copied exactly. Add no other figures and no claims beyond the table.")


def table_text(rows: list[dict]) -> str:
    return "\n".join(
        f"- {r['name']}: place on {r['tier_name']}, p95 {r['chosen']['p95']} ms against a "
        f"{r['target_ms']:g} ms target, {r['chosen']['cost_per_1m']} cost per million runs"
        for r in rows)


def deterministic(rows: list[dict]) -> str:
    return "Placement from the measurements:\n" + table_text(rows)


def check(text: str, report: dict, rows: list[dict]) -> list[str]:
    allowed = evidence_numbers(report, rows)
    problems = []
    nums = {float(t) for t in NUM.findall(text)}
    missing = [r["name"] for r in rows
               if not any(abs(n - r["chosen"]["p95"]) < 0.006 for n in nums)]
    if missing:
        problems.append(f"no p95 figure cited for {len(missing)} workload(s)")
    for tok in NUM.findall(text):
        v = float(tok)
        if v <= 12 and v == int(v):
            continue
        if not any(abs(v - a) <= max(0.06, abs(a) * 0.005) for a in allowed):
            problems.append(f"number {tok} is not in the measurements")
    return problems


def memo(report: dict, rows: list[dict], visitor: str = "") -> dict:
    try:
        got = llm.chat(SYSTEM, table_text(rows), visitor=visitor, max_tokens=170)
    except llm.GatewayUnavailable as exc:
        return {"text": deterministic(rows), "source": "code", "note": f"model unavailable: {exc}"}
    problems = check(got["text"], report, rows)
    if problems:
        return {"text": deterministic(rows), "source": "code", "tier": got["tier"],
                "note": "model draft rejected: " + "; ".join(problems[:3])}
    return {"text": got["text"], "source": "model", "tier": got["tier"], "model": got["model"],
            "note": "every number in the draft appears in the measurements"}


KEYWORDS = {
    "point": ("lookup", "by id", "single", "fetch one", "get one"),
    "recent": ("latest", "recent", "last 50", "feed", "timeline", "history"),
    "dashboard": ("dashboard", "customer-facing", "per customer", "per tenant", "chart", "week"),
    "rollup": ("rollup", "report", "all customers", "total", "group by", "portfolio"),
    "export": ("export", "training", "feature", "ml", "model", "batch", "backfill"),
}


def classify_keywords(text: str) -> str:
    low = text.lower()
    scores = {k: sum(low.count(w) for w in ws) for k, ws in KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else "dashboard"


def classify(text: str, visitor: str = "") -> dict:
    keys = [w.key for w in WORKLOADS]
    listing = "\n".join(f"{w.key}: {w.shape}" for w in WORKLOADS)
    try:
        got = llm.chat("Pick the one workload shape that best matches the description. "
                       "Answer with the key only.\n" + listing, text, visitor=visitor,
                       max_tokens=8)
        answer = got["text"].strip().lower().strip(".`'\" ")
        if answer in keys:
            return {"key": answer, "source": "model", "tier": got["tier"], "model": got["model"]}
        note = f"model answered {answer[:20]!r}, which is not a known shape"
    except llm.GatewayUnavailable as exc:
        note = f"model unavailable: {exc}"
    return {"key": classify_keywords(text), "source": "keywords", "note": note}

