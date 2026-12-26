"""Writes the invented client history into src/navcheck/sample. Same seed, same files."""
import random
from datetime import date, timedelta
from pathlib import Path

FUNDS = [  # fund, asset class, first NAV, benchmark start, daily benchmark move (bps), largest normal difference (bps)
    ("Alder Global Equity", "Developed equity", 24.18, 3120.0, 70, 18),
    ("Hazel Dividend Equity", "Developed equity", 18.62, 1845.0, 60, 18),
    ("Birch Small Companies", "Small cap equity", 31.07, 2210.0, 95, 38),
    ("Cedar Emerging Markets", "Emerging markets equity", 12.44, 1102.0, 90, 78),
    ("Gorse Balanced Income", "Balanced", 15.90, 1510.0, 40, 15),
    ("Elm High Income", "High yield bond", 9.36, 910.0, 25, 33),
    ("Dogwood Core Bond", "Investment grade bond", 10.72, 640.0, 18, 11),
    ("Fir Short Duration", "Short-term bond", 10.05, 402.0, 2, 6),
]
ERRORS = {  # (fund, day): (size in bps, cause)
    ("Alder Global Equity", "2026-10-14"): (92, "Stock split loaded a day late"),
    ("Cedar Emerging Markets", "2026-10-20"): (-128, "Wrong exchange rate on one market"),
    ("Birch Small Companies", "2026-10-21"): (57, "Two stale prices"),
    ("Hazel Dividend Equity", "2026-10-27"): (-74, "Dividend income booked twice"),
    ("Dogwood Core Bond", "2026-10-30"): (None, "Price feed stopped and the NAV repeated for a second day"),
    ("Fir Short Duration", "2026-11-05"): (-22, "Interest accrual missed"),
    ("Cedar Emerging Markets", "2026-11-12"): (140, "Trade booked at the wrong price"),
}
PLANTED = {("Birch Small Companies", "2026-10-13"): 63, ("Birch Small Companies", "2026-11-09"): -58}
DISTRIBUTIONS = {  # (fund, ex-date): share of NAV in bps
    ("Elm High Income", "2026-10-15"): 90, ("Elm High Income", "2026-11-16"): 90,
    ("Gorse Balanced Income", "2026-10-28"): 75, ("Hazel Dividend Equity", "2026-11-03"): 84,
    ("Dogwood Core Bond", "2026-11-04"): 25, ("Fir Short Duration", "2026-10-09"): 30,
    ("Fir Short Duration", "2026-11-10"): 30,
}
REPEATED = {("Dogwood Core Bond", "2026-10-29"), ("Dogwood Core Bond", "2026-10-30"), ("Fir Short Duration", "2026-10-08")}
NO_BENCHMARK = {("Cedar Emerging Markets", "2026-11-12")}
NO_NAV = {("Gorse Balanced Income", "2026-11-18")}
BENCHMARK_MOVE = {("Dogwood Core Bond", "2026-10-29"): 7, ("Dogwood Core Bond", "2026-10-30"): 9,
                  ("Fir Short Duration", "2026-10-08"): 3}


def business_days(start: date, count: int) -> list[str]:
    days, d = [], start
    while len(days) < count:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    return days


def build() -> dict[str, str]:
    rng = random.Random(20261001)
    days = business_days(date(2026, 10, 1), 40)
    nav, bench, dist, log = [], [], [], []
    for fund, asset_class, nav0, bench0, swing, normal in FUNDS:
        published, true, level = nav0, nav0, bench0
        for i, day in enumerate(days):
            key = (fund, day)
            if i:
                move = BENCHMARK_MOVE.get(key, rng.uniform(-swing, swing))
                new_level = round(level * (1 + move / 1e4), 2)
                bench_bps = (new_level / level - 1) * 1e4
                level = new_level
                paid = round(true * DISTRIBUTIONS[key] / 1e4, 4) if key in DISTRIBUTIONS else 0
                if paid:
                    dist.append((day, fund, f"{paid:.4f}"))
                gap = PLANTED.get(key, rng.uniform(-normal, normal))
                before = published if key in REPEATED else true
                right = round(true * (1 + (bench_bps + gap) / 1e4) - paid, 4)
                published = right
                if key in REPEATED:
                    published = before
                    right = round(true * (1 + bench_bps / 1e4), 4) if key in ERRORS else before
                elif key in ERRORS:
                    published = round(true * (1 + (bench_bps + ERRORS[key][0]) / 1e4) - paid, 4)
                true = right
                if key in ERRORS:
                    log.append((day, fund, f"{true:.4f}", ERRORS[key][1]))
            if key not in NO_NAV:
                nav.append((day, fund, asset_class, f"{published:.4f}"))
            if key not in NO_BENCHMARK:
                bench.append((day, fund, f"{level:.2f}"))

    def text(header: str, rows: list[tuple]) -> str:
        return "\n".join([header, *(",".join(r) for r in sorted(rows))]) + "\n"

    return {
        "nav.csv": text("nav_date,fund,asset_class,nav_per_share", nav),
        "benchmark.csv": text("nav_date,fund,benchmark_level", bench),
        "distributions.csv": text("ex_date,fund,amount_per_share", dist),
        "errors.csv": text("nav_date,fund,corrected_nav,cause", log),
    }


if __name__ == "__main__":
    out = Path(__file__).parents[1] / "src" / "navcheck" / "sample"
    for name, body in build().items():
        (out / name).write_text(body)
