"""Did shipped work pay? Growth is split into branded demand, the market, and the work itself."""
import math

from .models import Result

MIN_WEEKS = 4


def measure(r: Result) -> dict:
    out = {"id": r.id, "title": r.title, "kind": r.kind, "expected": r.expected, "raw": 0.0, "brand": 0.0, "market": 0.0,
           "work": 0.0, "margin": 0.0, "monthly": 0.0, "verdict": "unusable", "note": "", "counts": False, "line": []}
    n, m = len(r.changed_before), len(r.changed_after)
    if n != len(r.untouched_before) or m != len(r.untouched_after):
        return {**out, "note": "Changed and untouched pages need the same number of weeks."}
    if (r.brand_before or r.brand_after) and (len(r.brand_before), len(r.brand_after)) != (n, m):
        return {**out, "note": "Branded clicks need the same weeks as the changed pages, or none at all."}
    if n < MIN_WEEKS or not m:
        return {**out, "note": f"Needs at least {MIN_WEEKS} weeks before the change and one after."}
    if not sum(r.untouched_before):
        return {**out, "note": "The untouched pages had no clicks before, so they cannot show the market."}

    ratio = sum(r.changed_before) / sum(r.untouched_before)
    normal = [ratio * u for u in r.untouched_after]
    left = [c - ratio * u for c, u in zip(r.changed_before, r.untouched_before, strict=True)]
    # A quiet run before the change must not make ordinary week-to-week noise look like proof.
    spread = max(math.sqrt(sum(x * x for x in left) / (n - 1)), math.sqrt(sum(r.changed_before) / n))
    margin = 2 * spread * math.sqrt(m + m * m / n)
    base = sum(r.changed_before) / n * m
    brand = sum(r.brand_after) - sum(r.brand_before) / n * m if r.brand_before else 0.0
    work = sum(r.changed_after) - sum(normal)
    market = sum(normal) - base
    early = m < MIN_WEEKS
    if early:
        verdict, note = "early", f"{m} of {MIN_WEEKS} weeks in. Too early to count."
    elif work > margin:
        verdict, note = "worked", "Beyond what the untouched pages explain."
    elif work < -margin:
        verdict, note = "hurt", "The changed pages did worse than the untouched ones. Consider undoing it."
    else:
        verdict, note = "unclear", "Smaller than the normal swing from week to week."
    return {**out, "raw": brand + market + work, "brand": brand, "market": market, "work": work, "margin": margin,
            "monthly": work / m * 4, "verdict": verdict, "note": note, "counts": r.counted and not early,
            "line": [{"actual": a, "normal": e, "after": i >= n} for i, (a, e) in enumerate(
                zip([*r.changed_before, *r.changed_after], [ratio * u for u in [*r.untouched_before, *r.untouched_after]],
                    strict=True))]}
