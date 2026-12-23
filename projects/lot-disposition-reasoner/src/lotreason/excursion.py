"""Statistical excursion detection; its findings become facts for the reasoner."""

from statistics import mean, stdev

from .data import CD_SPEC, MONITORS, PARTICLE_LIMIT

SIGMAS = 3


def chambers() -> list[dict]:
    out = []
    for name, (baseline, recent) in MONITORS.items():
        limit = mean(baseline) + SIGMAS * stdev(baseline) / len(recent) ** 0.5
        out.append(
            {
                "chamber": name,
                "baseline": round(mean(baseline), 1),
                "limit": round(limit, 1),
                "recent": round(mean(recent), 1),
                "excursion": mean(recent) > limit,
                "series": baseline + recent,
            }
        )
    return out


def commonality(lots: list[dict]) -> list[dict]:
    """How over-represented each chamber is among failing lots (lift)."""
    lo, hi = CD_SPEC
    bad = [
        x
        for x in lots
        if x["particles"] > PARTICLE_LIMIT or (x["cd"] is not None and not lo <= x["cd"] <= hi)
    ]
    out = []
    for name in MONITORS:
        ran = sum(x["chamber"] == name for x in lots)
        failed = sum(x["chamber"] == name for x in bad)
        lift = (failed / len(bad)) / (ran / len(lots)) if bad and ran else 0.0
        out.append({"chamber": name, "lots": ran, "failing": failed, "lift": round(lift, 2)})
    return sorted(out, key=lambda r: -r["lift"])
