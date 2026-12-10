"""Baseline a team's delivery from its pull requests, find the slow stage and check the improvement targets."""

from __future__ import annotations

import math
from statistics import median

NAME = "delivery-baseline-tracker"
TITLE = "Team delivery baseline: cycle time, throughput, deploy frequency"
TAGLINE = "A new engineering manager has to baseline a team's delivery, then improve two of three numbers by 20 percent or more. The numbers here are computed from the team's pull requests. A model proposes the targets; code checks them."
INPUT_LABEL = "Baseline from six weeks of pull requests"
PLAN_LABEL = "Plan to share with the team and with Product"
APPROVE_LABEL = "Adopt these targets (simulated)"
MAX_TOKENS = 120
Rejected = type("Rejected", (Exception,), {})

WEEKS = 6
MIN_PRS = 20
STAGES = ("coding", "review_wait", "ci", "release_wait")
STAGE_LABEL = {"coding": "Coding", "review_wait": "Waiting for review", "ci": "CI runs and fixes", "release_wait": "Waiting for release"}
METRICS = ("cycle_time_hours", "prs_per_week", "deploys_per_week")
METRIC_LABEL = {"cycle_time_hours": "cycle time (hours)", "prs_per_week": "merged pull requests per week", "deploys_per_week": "deploys per week"}
FIX = {
    "review_wait": "a review rota with a same-day first response, smaller pull requests, and an AI first pass so the tech lead is not the only reviewer",
    "ci": "run the test suite in parallel, cache dependencies and quarantine flaky tests",
    "release_wait": "replace the weekly release window with a daily automated deploy and a one-step rollback",
}
PAIR = {
    "review_wait": ("cycle_time_hours", "prs_per_week"),
    "ci": ("cycle_time_hours", "prs_per_week"),
    "release_wait": ("cycle_time_hours", "deploys_per_week"),
}
AUTHORS = ("tech lead", "engineer A", "engineer B", "engineer C", "contractor D", "contractor E")
TITLES = ("order status filter", "refund queue paging", "pharmacy sync retry", "agent inbox search", "bulk reassign", "audit log export", "SLA timer fix", "address validation")


def _prs(count: int, stages: tuple[int, int, int, int], deploy_days: tuple[int, ...]) -> list[dict]:
    out = []
    for i in range(count):
        wobble = (0.7, 1.0, 1.3, 0.9, 1.1)[i % 5]
        hours = {s: max(1, round(h * wobble)) for s, h in zip(STAGES, stages, strict=True)}
        week = i * WEEKS // count
        out.append({"id": 101 + i, "title": TITLES[i % len(TITLES)], "author": AUTHORS[i % len(AUTHORS)],
                    "week": week + 1, "deploy_day": week * 5 + deploy_days[i % len(deploy_days)], **hours})
    return out


def measure(prs: list[dict]) -> dict:
    stages = {s: median(p[s] for p in prs) for s in STAGES}
    ranked = sorted(STAGES[1:], key=lambda s: (-stages[s], s))
    clear = len(prs) >= MIN_PRS and stages[ranked[0]] >= 1.2 * stages[ranked[1]]
    return {
        "prs": len(prs),
        "cycle_time_hours": round(median(sum(p[s] for s in STAGES) for p in prs), 1),
        "prs_per_week": round(len(prs) / WEEKS, 1),
        "deploys_per_week": round(len({p["deploy_day"] for p in prs}) / WEEKS, 1),
        "stages": stages,
        "bottleneck": ranked[0] if clear else None,
        "weekly": [sum(p["week"] == w for p in prs) for w in range(1, WEEKS + 1)],
    }


def target_floor(metric: str, base: float) -> float:
    """The smallest change that counts as a 20 percent improvement."""
    if metric == "cycle_time_hours":
        return math.floor(base * 8 + 1e-9) / 10
    return math.ceil(base * 12 - 1e-9) / 10


def _case(cid, title, blurb, prs, guided=False):
    m = measure(prs)
    lines = [f"pull requests: {m['prs']} in {WEEKS} weeks"]
    lines += [f"{k}: {m[k]}" for k in METRICS]
    lines.append("median hours per stage: " + ", ".join(f"{s} {m['stages'][s]}" for s in STAGES))
    lines.append("rule: bottleneck is the largest stage other than coding. Pick exactly two metrics. A target must improve its metric by at least 20 percent "
                 "(cycle_time_hours at most 0.8 x baseline, the others at least 1.2 x baseline) and by no more than double.")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "metrics": m, "sample": prs[:8], "body": "\n".join(lines)}


CASES = [
    _case("operations-tools", "Operations tools team", "Tech lead, three engineers and two contractors. The lead reviews almost everything and also writes code.",
          _prs(30, (11, 34, 5, 9), (2, 4)), guided=True),
    _case("weekly-release", "Team with a weekly release window", "Work is reviewed quickly, then waits for Thursday.",
          _prs(36, (10, 6, 4, 41), (4,))),
    _case("slow-ci", "Team with a slow pipeline", "Flaky tests mean most changes run CI more than once.",
          _prs(27, (12, 7, 29, 8), (1, 3, 5))),
    _case("new-team", "New team, two weeks of history", "Too few pull requests to call anything a baseline.",
          _prs(11, (14, 20, 6, 8), (3,))),
    _case("even-waits", "No single bottleneck", "Review, CI and release each take about as long.",
          _prs(30, (12, 15, 14, 14), (2, 4))),
]
ABSTAIN = {
    "new-team": f"only 11 pull requests; a baseline needs at least {MIN_PRS}. Keep collecting before promising a number.",
    "even-waits": "no stage is clearly the slowest; ask the team in 1:1s what blocks them before picking one.",
}


def deterministic(case: dict) -> dict | None:
    m = case["metrics"]
    b = m["bottleneck"]
    if b is None:
        return None
    return {"bottleneck": b, "targets": {k: target_floor(k, m[k]) for k in PAIR[b]}}


def prompt(case: dict) -> tuple[str, str]:
    return ("You advise an engineering manager. Reply with one JSON object only: "
            '{"bottleneck":"review_wait"|"ci"|"release_wait","targets":{metric name: number, metric name: number}}. '
            "Apply the rule in the data exactly.", case["body"])


def verify(case: dict, p: dict) -> dict:
    m = case["metrics"]
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("enough history", m["prs"] >= MIN_PRS, f"{m['prs']} pull requests; at least {MIN_PRS} needed")
    chk("slowest stage", p.get("bottleneck") == m["bottleneck"], f"the pull requests show {m['bottleneck']}; proposal says {p.get('bottleneck')}")
    t = p.get("targets")
    chk("two metrics", isinstance(t, dict) and len(t) == 2 and set(t) <= set(METRICS), f"exactly two of {', '.join(METRICS)}")
    for k, v in t.items():
        base, edge = m[k], target_floor(k, m[k])
        number = isinstance(v, int | float) and not isinstance(v, bool)
        lower = k == "cycle_time_hours"
        chk(f"{METRIC_LABEL[k]}: at least 20% better", number and (v <= edge if lower else v >= edge),
            f"baseline {base}; needs {'at most' if lower else 'at least'} {edge}; proposal says {v}")
        chk(f"{METRIC_LABEL[k]}: believable", number and (v >= base / 2 if lower else v <= base * 2),
            f"must be no {'lower than half' if lower else 'higher than double'} the baseline of {base}; proposal says {v}")
    return {"checks": checks, "summary": f"Slowest stage: {STAGE_LABEL[m['bottleneck']].lower()} ({m['stages'][m['bottleneck']]}h median)"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    m = case["metrics"]
    b = p["bottleneck"]
    steps = [f"First fix the '{STAGE_LABEL[b]}' stage: {FIX[b]}."]
    steps += [f"By day 180, move {METRIC_LABEL[k]} from {m[k]} to {v}." for k, v in p["targets"].items()]
    steps.append("Review these numbers with the team every two weeks, for the team as a whole and never to rank people.")
    steps.append("Tell Product what moves out of the quarter to make room for the fix.")
    return steps


_OPS = CASES[0]["metrics"]
_GOOD = deterministic(CASES[0])
BAD_PROPOSALS = [
    {"id": "blames-coding", "case": "operations-tools", "title": "Blames the engineers' coding speed",
     "proposal": {**_GOOD, "bottleneck": "coding"}},
    {"id": "too-small", "case": "operations-tools", "title": "Calls a 5% gain a win",
     "proposal": {**_GOOD, "targets": {"cycle_time_hours": round(_OPS["cycle_time_hours"] * 0.95, 1), "prs_per_week": _GOOD["targets"]["prs_per_week"]}}},
    {"id": "one-metric", "case": "operations-tools", "title": "Commits to only one number",
     "proposal": {**_GOOD, "targets": {"cycle_time_hours": _GOOD["targets"]["cycle_time_hours"]}}},
    {"id": "overpromise", "case": "operations-tools", "title": "Promises five times the throughput",
     "proposal": {**_GOOD, "targets": {**_GOOD["targets"], "prs_per_week": _OPS["prs_per_week"] * 5}}},
    {"id": "vanity-metric", "case": "operations-tools", "title": "Swaps in lines of code",
     "proposal": {**_GOOD, "targets": {"cycle_time_hours": _GOOD["targets"]["cycle_time_hours"], "lines_of_code": 9000}}},
]
