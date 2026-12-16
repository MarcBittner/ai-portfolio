"""Delivery measures computed from the pull requests, the slow stage, and the code check on any proposed targets."""

from __future__ import annotations

import math
from statistics import median

from t3review import clock, seed
from t3review.seed import STAGES, WEEKS

MIN_PRS = 20
CLEAR_RATIO = 1.2
STAGE_LABEL = {"coding": "Coding", "review_wait": "Waiting for review", "ci": "CI runs and fixes", "release_wait": "Waiting for release"}
METRICS = ("cycle_time_hours", "prs_per_week", "deploys_per_week")
METRIC_LABEL = {"cycle_time_hours": "cycle time (hours)", "prs_per_week": "merged pull requests per week", "deploys_per_week": "deploy windows used per week"}
PAIR = {
    "review_wait": ("cycle_time_hours", "prs_per_week"),
    "ci": ("cycle_time_hours", "prs_per_week"),
    "release_wait": ("cycle_time_hours", "deploys_per_week"),
}
FIX = {
    "review_wait": "put a second reviewer rota on the other side of the time-zone gap, cap pull requests at one reviewable change, and give every pull request a named first reviewer",
    "ci": "quarantine the flaky Kafka integration tests, run the rest in parallel against a pinned local broker image, and block merges on a flake budget",
    "release_wait": "move from three fixed release trains a week to deploy-on-merge behind a flag, with a one-step rollback",
}
ABSTAIN_REASON = {
    "few": "fewer than {n} pull requests in six weeks; keep collecting before promising a number.",
    "even": "no stage is at least {r} times the next one; ask the team in 1:1s what blocks them before choosing a fix.",
}
Rejected = type("Rejected", (Exception,), {})


def _med(vals) -> float:
    return round(float(median(vals)), 1)


def measure(prs: list[dict]) -> dict:
    stages = {s: _med(p[s] for p in prs) for s in STAGES}
    ranked = sorted(STAGES[1:], key=lambda s: (-stages[s], s))
    clear = len(prs) >= MIN_PRS and stages[ranked[0]] >= CLEAR_RATIO * stages[ranked[1]]
    windows = {(math.floor(p["released"] / 24), int(p["released"] % 24 // 12)) for p in prs}
    return {
        "prs": len(prs),
        "cycle_time_hours": _med(sum(p[s] for s in STAGES) for p in prs),
        "prs_per_week": round(len(prs) / WEEKS, 1),
        "deploys_per_week": round(len(windows) / WEEKS, 1),
        "stages": stages,
        "bottleneck": ranked[0] if clear else None,
        "weekly": [sum(p["week"] == w for p in prs) for w in range(WEEKS)],
    }


def target_floor(metric: str, base: float) -> float:
    if metric == "cycle_time_hours":
        return math.floor(base * 8 + 1e-9) / 10
    return math.ceil(base * 12 - 1e-9) / 10


def deterministic(m: dict) -> dict | None:
    b = m["bottleneck"]
    if b is None:
        return None
    return {"bottleneck": b, "targets": {k: target_floor(k, m[k]) for k in PAIR[b]}}


def abstain_reason(m: dict) -> str:
    if m["prs"] < MIN_PRS:
        return ABSTAIN_REASON["few"].format(n=MIN_PRS)
    return ABSTAIN_REASON["even"].format(r=CLEAR_RATIO)


def verify(m: dict, p: dict) -> dict:
    checks: list[dict] = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("enough history", m["prs"] >= MIN_PRS, f"{m['prs']} pull requests; at least {MIN_PRS} needed")
    chk("slowest stage", m["bottleneck"] is not None and p.get("bottleneck") == m["bottleneck"],
        f"the pull requests show {m['bottleneck'] or 'no clear stage'}; proposal says {p.get('bottleneck')}")
    t = p.get("targets")
    chk("two metrics", isinstance(t, dict) and len(t) == 2 and set(t) <= set(METRICS), f"exactly two of {', '.join(METRICS)}; proposal names {sorted(t) if isinstance(t, dict) else t}")
    assert isinstance(t, dict)
    for k, v in t.items():
        base, edge = m[k], target_floor(k, m[k])
        number = isinstance(v, int | float) and not isinstance(v, bool)
        lower = k == "cycle_time_hours"
        chk(f"{METRIC_LABEL[k]}: at least 20% better", number and (v <= edge if lower else v >= edge),
            f"baseline {base}; needs {'at most' if lower else 'at least'} {edge}; proposal says {v}")
        chk(f"{METRIC_LABEL[k]}: believable", number and (v >= base / 2 if lower else v <= base * 2),
            f"must be no {'lower than half' if lower else 'higher than double'} the baseline of {base}; proposal says {v}")
    return {"checks": checks, "summary": f"Slowest stage: {STAGE_LABEL[m['bottleneck']].lower()} ({m['stages'][m['bottleneck']]}h median)"}


def handoff(team: dict, prs: list[dict]) -> dict:
    lost = [p["handoff_lost"] for p in prs]
    cross = [p for p in prs if p["author_zone"] != p["reviewer_zone"]]
    pairs: dict[tuple[str, str], list[dict]] = {}
    for p in cross:
        pairs.setdefault((p["author_zone"], p["reviewer_zone"]), []).append(p)
    rows = sorted(({"author_zone": a, "reviewer_zone": r, "prs": len(v), "median_wait": _med(x["review_wait"] for x in v), "median_lost": _med(x["handoff_lost"] for x in v)}
                   for (a, r), v in pairs.items()), key=lambda r: -r["median_lost"] * r["prs"])
    review = sum(p["review_wait"] for p in prs)
    return {
        "median_lost_hours": _med(lost), "median_lost_cross_hours": _med(p["handoff_lost"] for p in cross) if cross else 0.0, "total_lost_hours": round(sum(lost), 1), "lost_per_week": round(sum(lost) / WEEKS, 1),
        "share_of_review_wait": round(sum(lost) / review, 2) if review else 0.0,
        "cross_zone_pct": round(100 * len(cross) / len(prs)), "cross_prs": len(cross), "weeks": WEEKS, "max_lost_hours": max(lost) if lost else 0.0, "pairs": rows,
    }


def rota_options(team: dict, prs: list[dict]) -> list[dict]:
    base = _med(sum(p[s] for s in STAGES) for p in prs)
    out = []
    for z in clock.ZONES:
        tl = [seed.timeline(p, team, z) for p in prs]
        cycle = _med(sum(t[s] for s in STAGES) for t in tl)
        out.append({"zone": z, "label": f"Second reviewer rota in {clock.ZONE_LABEL[z]} working hours", "cycle_time_hours": cycle,
                    "review_wait_hours": _med(t["review_wait"] for t in tl), "cycle_change_pct": round(100 * (cycle - base) / base, 1),
                    "handoff_lost_hours": _med(t["handoff_lost"] for t in tl)})
    return out


def best_rota(options: list[dict]) -> dict | None:
    best = min(options, key=lambda o: o["cycle_time_hours"])
    return best if best["cycle_change_pct"] <= -3 else None


def plan(m: dict, p: dict, rota: dict | None) -> list[str]:
    b = p["bottleneck"]
    steps = [f"First fix '{STAGE_LABEL[b]}': {FIX[b]}."]
    if b == "review_wait" and rota:
        steps.append(f"Start with a second reviewer rota in {clock.ZONE_LABEL[rota['zone']]} working hours; replaying the six weeks with it puts median cycle time at {rota['cycle_time_hours']}h ({rota['cycle_change_pct']}%).")
    steps += [f"By end of quarter, move {METRIC_LABEL[k]} from {m[k]} to {v}." for k, v in p["targets"].items()]
    steps.append("Review these numbers with the team every two weeks, for the team as a whole and never to rank people.")
    steps.append("Tell Product which commitments move to make room for the fix.")
    return steps


def commitment_status(c: dict) -> dict:
    gap = c["delivered_pct"] - c["planned_pct"]
    return {**c, "gap_pct": gap, "on_track": gap >= -seed.SLACK_PCT}


def team_view(team_id: str) -> dict:
    team = seed.BY_ID[team_id]
    prs = seed.HISTORY[team_id]
    m = measure(prs)
    ho = handoff(team, prs)
    opts = rota_options(team, prs)
    det = deterministic(m)
    rota = best_rota(opts) if m["bottleneck"] == "review_wait" else None
    proposal = None
    if det:
        result = verify(m, det)
        result["plan"] = plan(m, det, rota)
        proposal = {"proposal": det, "result": result}
    open_prs = [{k: p[k] for k in ("id", "title", "author", "author_zone", "reviewer_zone", "state", "age_hours", "reviewer_in_hours")} for p in seed.OPEN[team_id][:8]]
    sample = [{k: p[k] for k in ("id", "title", "author", "author_zone", "reviewer_zone", "coding", "review_wait", "ci", "release_wait", "handoff_lost")} for p in prs[:8]]
    return {
        "id": team_id, "name": team["name"], "stack": team["stack"], "blurb": team["blurb"], "metrics": m, "handoff": ho, "rota_options": opts, "recommended_rota": rota,
        "proposal": proposal, "abstain": None if det else abstain_reason(m), "open_prs": open_prs, "sample": sample,
        "release_mode": "three release trains a week (Mon, Wed, Fri 16:00 UTC)" if team["release"] == "train" else "deploys on merge",
        "zones": sorted({a[1] for a in team["authors"]}),
    }


def org_view() -> dict:
    teams = []
    for t in seed.TEAMS:
        v = team_view(t["id"])
        cs = [commitment_status(c) for c in seed.COMMITMENTS if c["team"] == t["id"]]
        teams.append({"id": t["id"], "name": t["name"], "stack": t["stack"], "blurb": t["blurb"], "metrics": v["metrics"], "handoff_lost_hours": v["handoff"]["median_lost_hours"],
                      "commitments": cs, "zones": v["zones"]})
    cs = [commitment_status(c) for c in seed.COMMITMENTS]
    return {"teams": teams, "commitments": cs, "on_track": sum(c["on_track"] for c in cs), "total": len(cs), "weeks": WEEKS, "window_end": clock.iso(WEEKS * clock.WEEK)}
