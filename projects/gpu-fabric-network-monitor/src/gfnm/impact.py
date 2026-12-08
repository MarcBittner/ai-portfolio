"""Lost GPU-hours and the fabric goodput SLI.

Cost model (illustrative, to be calibrated against real job step times): collectives are synchronous, so the
slowest link on the job's paths slows every GPU in the job. Per link and minute the slowdown is the largest of
 - frame errors: 10 % per 100 ppm above the free 2 ppm, capped at 80 %
 - carrier flaps: 50 % per flap in the minute (a stalled collective), capped at 100 %
 - PFC pauses: (pps - 50) / 1500 above 50 pps, capped at 60 %
Lost GPU-hours = sum over minutes of (largest slowdown on the job's links) x job GPUs / 60.
Goodput SLI = 1 - lost / (job GPUs x window hours). Error budget = 0.5 % of the whole fleet's GPU-hours over 30 days;
the daily rate holds the larger of the last 15 minutes' and the since-first-degraded average slowdown for a day
(an intermittent fault is not zero just because the last minutes were quiet)."""
from __future__ import annotations

from . import fabric

SLO = 0.995
FLEET_GPUS = len(fabric.HOSTS) * fabric.GPUS_PER_HOST
BUDGET_DAYS = 30
RATE_WINDOW = 15
FREE_PPM = 2.0
PFC_FREE = 50.0


def penalty(metric: str, v: float) -> float:
    if metric == "crc_ppm":
        return min(0.8, max(0.0, v - FREE_PPM) / 1000.0)
    if metric == "flaps":
        return min(1.0, 0.5 * v)
    if metric == "pfc_pps":
        return min(0.6, max(0.0, v - PFC_FREE) / 1500.0)
    return 0.0


def job_links(hosts: list[str]) -> set[str]:
    leaves = {fabric.HOSTS[h] for h in hosts}
    return {f"{h}~{fabric.HOSTS[h]}" for h in hosts} | {f"{lf}~{s}" for lf in leaves for s in fabric.SPINES}


def estimate(tags: dict, job: dict, n: int, key: str = "series") -> dict:
    links = job_links(job["hosts"])
    per_min = [0.0] * n
    worst = [None] * n
    for s in tags.values():
        if s["link"] not in links:
            continue
        for i, v in enumerate(s[key]):
            p = penalty(s["metric"], v)
            if p > per_min[i]:
                per_min[i], worst[i] = p, s["link"]
    gpus = job["gpus"]
    by_link: dict[str, float] = {}
    for p, lk in zip(per_min, worst, strict=True):
        if lk:
            by_link[lk] = by_link.get(lk, 0.0) + p * gpus / 60.0
    lost = sum(per_min) * gpus / 60.0
    avail = gpus * n / 60.0
    first = next((i for i, p in enumerate(per_min) if p >= 0.02), None)
    since = sum(per_min[first:]) / (n - first) if first is not None else 0.0
    rate = max(sum(per_min[-RATE_WINDOW:]) / RATE_WINDOW, since) * gpus * 24
    budget = (1 - SLO) * FLEET_GPUS * BUDGET_DAYS * 24
    return {
        "job": {"id": job["id"], "gpus": gpus, "hosts": job["hosts"]},
        "window_min": n,
        "lost_gpu_hours": round(lost, 2),
        "degraded_min": sum(p >= 0.02 for p in per_min),
        "peak_slowdown": round(max(per_min), 3),
        "by_link": {k: round(v, 2) for k, v in sorted(by_link.items(), key=lambda kv: -kv[1])},
        "worst_link": max(by_link, key=lambda k: by_link[k]) if by_link else None,
        "goodput_sli": round(1 - lost / avail, 4),
        "slo": SLO,
        "budget_30d_gpu_hours": round(budget, 1),
        "budget_burn_pct": round(100 * lost / budget, 2),
        "gpu_hours_per_day_if_unfixed": round(rate, 1),
        "hours_to_exhaust_budget": round(budget / (rate / 24), 1) if rate > 0 else None,
        "per_min": [round(p, 3) for p in per_min],
    }
