"""Team delivery baselines from a seeded synthetic month, and the decision record built on them. No per-person figures exist."""
from __future__ import annotations

import random
import re
import statistics
from typing import Any

from . import gates, llm
from .samples import EXTRA, QUEUE

TEAMS = ("web", "mobile", "platform")
STAGES = ("ci", "review", "qa")
# assumed medians in hours for today's process; sliders change the review wait
BASE = {"web": (0.7, 5.0, 9.0), "mobile": (1.4, 4.0, 20.0), "platform": (0.6, 11.0, 3.0)}
ADVICE = {
    "ci": "Run only the affected suites and shard the slowest one.",
    "review": "Send low-risk changes through the gate so reviewers read fewer, riskier diffs.",
    "qa": "Turn the most repeated manual pass into an automated suite on this team's surface.",
}


def month(seed: int = 7, per_team: int = 120) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    pool = QUEUE + EXTRA
    rows = []
    for team in TEAMS:
        mine = [p for p in pool if p.team == team]
        for _ in range(per_team):
            p = rng.choice(mine)
            ci, rev, qa = (h * rng.uniform(0.5, 1.7) for h in BASE[team])
            rows.append({"team": team, "pr": p, "ci": ci, "review": rev, "qa": qa})
    return rows


def report(review_factor: float = 1.0) -> dict[str, Any]:
    teams = {}
    full = gates.ci_cost(list(gates.SUITES))
    totals = {"prs": 0, "full_usd": 0.0, "selected_usd": 0.0, "full_min": 0, "selected_min": 0}
    rows = month()
    for team in TEAMS:
        mine = [r for r in rows if r["team"] == team]
        now = {s: statistics.median(r[s] * (review_factor if s == "review" else 1) for r in mine) for s in STAGES}
        gated: dict[str, list[float]] = {s: [] for s in STAGES}
        for r in mine:
            p = r["pr"]
            lane = gates.decide(p)["lane"]
            cost = gates.ci_cost(gates.select(p))
            totals["prs"] += 1
            totals["full_usd"] += full["usd"]
            totals["selected_usd"] += cost["usd"]
            totals["full_min"] += full["minutes"]
            totals["selected_min"] += cost["minutes"]
            gated["ci"].append(r["ci"] * cost["wall_minutes"] / full["wall_minutes"])
            gated["review"].append(0.1 if lane == "AUTO_MERGE" else r["review"] * review_factor)
            gated["qa"].append(cost["wall_minutes"] / 60 if lane == "AUTO_MERGE" else r["qa"])
        after = {s: statistics.median(v) for s, v in gated.items()}
        slow = max(STAGES, key=lambda s: now[s])
        teams[team] = {"now_h": {s: round(v, 1) for s, v in now.items()}, "gated_h": {s: round(v, 1) for s, v in after.items()},
                       "bottleneck": slow, "coach": ADVICE[slow]}
    totals = {k: round(v) for k, v in totals.items()}
    return {"teams": teams, "totals": totals, "simulated": True}


def facts(r: dict[str, Any]) -> list[str]:
    t = r["totals"]
    out = [f"{t['prs']} agent pull requests in the simulated month.",
           f"Running every suite costs ${t['full_usd']}; running affected suites costs ${t['selected_usd']}."]
    out += [f"The {name} team waits longest in {d['bottleneck']}: {d['now_h'][d['bottleneck']]} hours median." for name, d in r["teams"].items()]
    return out


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def check_numbers(text: str, source: list[str]) -> list[str]:
    return sorted(numbers(text) - numbers(" ".join(source)))


# The facts measure cost and today's waits only, so any asserted effect on these outcomes is unsupported.
_VERB = r"(?:increase|decrease|reduce|lower|raise|shorten|lengthen|improve|worsen|extend|add|cut|slow|speed)"
_ASSERTED = (rf"(?:\b{_VERB}(?:s|d|es|ed)\b|(?<=\w )(?<!\bto ){_VERB}\b|\b(?:increasing|decreasing|reducing|lowering|raising|shortening|lengthening|improving|worsening|extending|adding|cutting|slowing|speeding)\b"
             rf"|\b(?:will|would|may|might|can|could)\s+(?:\w+ly\s+)?{_VERB}\b|\b(?:leads?|leading|led) to\b|\bresult(?:s|ed|ing)? in\b|\bcaus(?:es?|ed|ing)\b|\b(?:longer|shorter|faster|slower)\b)")
_OUTCOME = r"\b(?:wait\w*|time|hours|delays?|defects?|quality|satisfaction|morale|throughput|velocity|risk)\b"
CLAIM = re.compile(rf"{_ASSERTED}[^.!?;]{{0,80}}?{_OUTCOME}|{_OUTCOME}[^.!?;]{{0,60}}?{_ASSERTED}", re.I)


def check_claims(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if CLAIM.search(s)]


def record(visitor: str = "", use_llm: bool = True, review_factor: float = 1.0) -> dict[str, Any]:
    r = report(review_factor)
    fx = facts(r)
    worst = max(r["teams"], key=lambda n: r["teams"][n]["now_h"][r["teams"][n]["bottleneck"]])
    template = f"Adopt the gate for the {worst} team first, then widen it once the escaped-defect rate holds for a month."
    text, source, rejected = template, "offline template", None
    if use_llm:
        try:
            reply = llm.chat("You write the Recommendation paragraph of an engineering decision record. Two sentences. Use only the facts given; invent no numbers. The facts do not say how any change affects waiting time, quality, risk or satisfaction, so do not claim that it does.",
                             "\n".join(fx), visitor, max_tokens=130)
        except llm.LimitReached:
            reply, source = None, "offline template (visitor model limit reached)"
        if reply:
            unknown = check_numbers(reply.text, fx)
            claims = check_claims(reply.text)
            if unknown or claims:
                why = (f"states numbers that are not in the facts: {', '.join(unknown)}" if unknown
                       else f"claims an effect the facts do not show: \"{claims[0]}\"")
                rejected = {"why": why, "text": reply.text[:500]}
                source = llm.source_label(reply, True)
            else:
                text, source = reply.text, llm.source_label(reply)
    doc = "\n".join(["# Decision record: gate agent-written pull requests", "", "## Context", *(f"- {x}" for x in fx), "",
                     "## Decision", "Code selects suites and blocks unsafe changes; a person approves schema, access and infrastructure changes.", "",
                     "## Recommendation", text, "",
                     "## Review in 30 days", "Escaped defects, time in CI, review and QA per team. Never ranked by person."])
    return {"markdown": doc, "source": source, "rejected": rejected}
