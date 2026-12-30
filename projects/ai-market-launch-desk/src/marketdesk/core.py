"""Ranking, the wording check, the case test and the channel plan. Plain rules, no model."""
import math
import re

from .data import CASES, CHANNELS, CHOICES, FIELDS, TOPICS

VAGUE = {
    "major": "name the companies", "significant": "give a number", "significantly": "give a number", "best": "name the benchmark and the metric",
    "top lab": "name the companies", "soon": "give a date", "agi": "define it as a test anyone can check", "breakthrough": "name the measurable result",
    "widely": "give a number", "successful": "give a number", "state of the art": "name the benchmark and the metric",
}
TIMEZONES = r"\b(UTC|ET|PT|EST|EDT|PST|PDT)\b"


def rank(weights: dict) -> list[dict]:
    rows = []
    for tid, kind, question, now, before, days, source, listed, where in TOPICS:
        volume = math.log10(now) / math.log10(10000)
        growth = max(0.0, min(1.0, (now / before - 1) / 2))
        clear = 1.0 if source else 0.2
        near = max(0.0, 1 - days / 365)
        parts = {"volume": volume, "growth": growth, "clear": clear, "near": near}
        total = sum(weights[k] for k in parts) or 1
        score = round(100 * sum(parts[k] * weights[k] for k in parts) / total)
        rows.append({"id": tid, "kind": kind, "question": question, "mentions": now, "change": round(100 * (now / before - 1)), "days": days,
                     "source": source, "listed": listed, "where": where, "score": score})
    return sorted(rows, key=lambda r: (r["listed"], -r["score"]))


def topic(tid: str) -> dict | None:
    return next((r for r in rank({"volume": 1, "growth": 1, "clear": 1, "near": 1}) if r["id"] == tid), None)


def lint(kind: str, question: str, source: str, cutoff: str, choices: dict) -> list[str]:
    out = []
    low = question.lower()
    for word, fix in VAGUE.items():
        if re.search(rf"\b{re.escape(word)}\b", low):
            out.append(f'"{word}" can be argued about: {fix}.')
    if not question.strip().endswith("?"):
        out.append("Write it as one yes or no question.")
    if not source.strip():
        out.append("No source of record: name the one page that decides.")
    if not re.search(r"\b20\d\d-\d\d-\d\d\b", cutoff):
        out.append("The cutoff needs a full date, as YYYY-MM-DD.")
    if not re.search(r"\b\d{1,2}:\d\d\b", cutoff) or not re.search(TIMEZONES, cutoff):
        out.append("The cutoff needs a time and a time zone.")
    for field in FIELDS[kind]:
        if choices.get(field) not in CHOICES[field][1]:
            out.append(f"Not decided: {CHOICES[field][0].lower()}.")
    return out


def cases(kind: str, choices: dict) -> list[dict]:
    return [{"case": text, "answer": answers.get(choices.get(field), "UNDECIDED"), "rule": CHOICES[field][0]}
            for field in FIELDS[kind] for text, answers in CASES[field]]


def plan(budget: int) -> dict:
    """Free channels first, then the best set of paid ones that fits the budget."""
    free = [c for c in CHANNELS if c[3] == 0]
    paid = [c for c in CHANNELS if c[3] > 0]
    best, best_key = [], (0, 0)
    for mask in range(1 << len(paid)):
        pick = [c for i, c in enumerate(paid) if mask >> i & 1]
        cost, traders = sum(c[3] for c in pick), sum(c[4] for c in pick)
        if cost <= budget and (traders, -cost) > best_key:
            best, best_key = pick, (traders, -cost)
    used = free + best
    spend, traders = sum(c[3] for c in used), sum(c[4] for c in used)
    return {"channels": [{"name": c[1], "kind": c[2], "cost": c[3], "traders": c[4]} for c in used], "spend": spend, "traders": traders,
            "per_trader": round(spend / traders, 2) if spend else 0}


def posts(question: str, source: str, cutoff: str) -> dict:
    return {
        "forum": f"New market: {question}\nIt is decided by one page, {source.strip()}, at {cutoff.strip()}. The awkward cases are written into the rules. Tell us what we missed.",
        "social": f"{question}\nStop arguing in the replies and take a side. Decided by {source.strip()} on {cutoff.strip()}.",
    }
