"""The questions the business asks, answered from the published tables."""

from math import sqrt

from .warehouse import LAST_MONTH, PRIOR_MONTH, Warehouse, metric_sql

DASHBOARDS = [
    ("agreed", "Agreed definition", "Families, from billing. Pauses, plan changes and quick returns excluded."),
    ("finance", "Finance dashboard", "Counts every ended billing row, including pauses and plan changes."),
    ("growth", "Growth dashboard", "Uses CRM churn marks, which are typed in by hand, over duplicate records."),
    ("product", "Product dashboard", "Counts silent phones, whether or not the family still pays."),
]
DIMENSIONS = {"channel": "How they heard of us", "activation": "Phone set up", "checkins": "First month of check-ins",
              "plan": "Plan"}
THIN = 20


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if not n:
        return 0.0, 0.0
    p = k / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, mid - half), min(1.0, mid + half)


def numbers(wh: Warehouse) -> list[dict]:
    out = []
    for key, title, note in DASHBOARDS:
        row = wh.query(metric_sql(key), {"month": LAST_MONTH})[0]
        before = wh.query(metric_sql(key), {"month": PRIOR_MONTH})[0]
        out.append({"key": key, "title": title, "note": note, "lost": row["lost"], "base": row["base"],
                    "rate": row["lost"] / row["base"], "prior_rate": before["lost"] / before["base"],
                    "sql": metric_sql(key)})
    return out


def bridge(wh: Warehouse) -> list[dict]:
    """Walks Finance's count down to the agreed count, one reason at a time."""
    counts = {r["outcome"]: r for r in wh.query(
        "select outcome, count(*) as n, list(family order by family)[:5] as examples "
        "from fct_subscription_ends where month = $month group by 1", {"month": LAST_MONTH})}
    total = sum(r["n"] for r in counts.values())
    steps = [{"label": "Ended billing rows (what Finance counts)", "value": total, "examples": []}]
    for outcome, label in [("changed plan", "Changed plan: still a customer"), ("paused", "Paused, for example a hospital stay"),
                           ("came back within 14 days", "Card failed or cancelled, back within 14 days")]:
        row = counts.get(outcome, {"n": 0, "examples": []})
        steps.append({"label": label, "value": -row["n"], "examples": row["examples"]})
    lost = counts.get("churned", {"n": 0, "examples": []})
    steps.append({"label": "Families actually lost", "value": lost["n"], "examples": lost["examples"]})
    return steps


def family(wh: Warehouse, name: str) -> list[dict]:
    return wh.query("select s.sub_id, s.plan, s.started_on, s.ended_on, s.end_reason, e.outcome "
                    "from stg_subscriptions s left join fct_subscription_ends e using (sub_id) "
                    "where s.family = $family order by s.started_on", {"family": name})


def why(wh: Warehouse, dimension: str) -> dict:
    """Splits the change in churn by one dimension into 'more of this group' and 'this group got worse'."""
    if dimension not in DIMENSIONS:
        raise KeyError(dimension)
    rows = wh.query(
        f"select d.{dimension} as segment, m.month, count(*) as base, count(*) filter (where m.churned) as lost "
        "from fct_family_months m join dim_families d using (family) "
        "where m.month in ($prior, $last) group by 1, 2", {"prior": PRIOR_MONTH, "last": LAST_MONTH})
    cells = {(r["segment"], r["month"]): (r["lost"], r["base"]) for r in rows}
    totals = {m: [sum(v[i] for (s, mm), v in cells.items() if mm == m) for i in (0, 1)]
              for m in (PRIOR_MONTH, LAST_MONTH)}
    prior_rate = totals[PRIOR_MONTH][0] / totals[PRIOR_MONTH][1]
    last_rate = totals[LAST_MONTH][0] / totals[LAST_MONTH][1]
    segments = []
    for segment in sorted({s for s, _ in cells}):
        k0, n0 = cells.get((segment, PRIOR_MONTH), (0, 0))
        k1, n1 = cells.get((segment, LAST_MONTH), (0, 0))
        r0, r1 = k0 / n0 if n0 else 0, k1 / n1 if n1 else 0
        w0, w1 = n0 / totals[PRIOR_MONTH][1], n1 / totals[LAST_MONTH][1]
        low, high = wilson(k1, n1)
        segments.append({"segment": segment, "base": n1, "lost": k1, "prior_rate": r0, "rate": r1, "low": low,
                         "high": high, "mix": (w1 - w0) * (r0 - prior_rate), "within": w1 * (r1 - r0),
                         "thin": k1 < THIN})
    return {"dimension": dimension, "prior_rate": prior_rate, "rate": last_rate, "segments": segments,
            **verdict(segments, prior_rate, last_rate)}


def verdict(segments: list[dict], prior_rate: float, rate: float) -> dict:
    change = rate - prior_rate
    top = max(segments, key=lambda s: s["mix"] + s["within"])
    worst = max(segments, key=lambda s: s["rate"])
    rest = [s for s in segments if s is not worst]
    added = top["mix"] + top["within"]
    others = change - added
    split = f"{top['mix'] * 100:+.1f} from its share of families changing, {top['within'] * 100:+.1f} from its own rate."
    can = [f"Churn moved from {prior_rate:.1%} to {rate:.1%} ({change * 100:+.1f} points).",
           f"'{top['segment']}' on its own added {added * 100:+.1f} points: {split}",
           f"All other groups together added {others * 100:+.1f} points."]
    cannot = ["This is a pattern in who left, not proof of why. A test (for example a setup call) would show cause."]
    if rest and worst["low"] > max(s["rate"] for s in rest):
        can.append(f"'{worst['segment']}' churns at {worst['rate']:.1%}, clearly above every other group.")
    else:
        cannot.append(f"'{worst['segment']}' looks worst, but its likely range overlaps another group.")
    for s in segments:
        if s["thin"]:
            cannot.append(f"'{s['segment']}' lost only {s['lost']} families: too few to read its change.")
    return {"can": can, "cannot": cannot}


def channels(wh: Warehouse) -> list[dict]:
    return wh.query("""
        with signups as (
          select channel, count(*) as signups, avg((activation = 'within 7 days')::int) as set_up_in_week
          from dim_families where started_on between date '2026-09-01' and date '2026-10-31' group by 1
        ), spend as (
          select channel, sum(spend_cents) / 100 as spend from raw_marketing_spend
          where month between date '2026-09-01' and date '2026-10-01' group by 1
        ), kept as (
          select d.channel, count(*) as kept from dim_families d
          where d.started_on between date '2026-09-01' and date '2026-10-31'
            and not exists (select 1 from fct_subscription_ends e where e.family = d.family and e.outcome = 'churned')
          group by 1
        )
        select channel, signups, set_up_in_week, kept * 1.0 / signups as still_here, spend / kept as cost_per_kept
        from signups join spend using (channel) join kept using (channel) order by cost_per_kept""")


def cohorts(wh: Warehouse) -> list[dict]:
    rows = wh.query("""
        with f as (select family, date_trunc('month', started_on)::date as cohort from dim_families),
             lost as (select family, month from fct_subscription_ends where outcome = 'churned'),
             ages as (select unnest(range(1, 7)) as age)
        select f.cohort, ages.age, count(*) as families,
               count(*) filter (where lost.month is null or datediff('month', f.cohort, lost.month) > ages.age) as kept
        from f cross join ages left join lost using (family)
        where f.cohort + to_months(ages.age) <= date '2026-11-01'
        group by 1, 2 order by 1, 2""")
    out: dict = {}
    for r in rows:
        c = out.setdefault(r["cohort"], {"cohort": r["cohort"].strftime("%b %Y"), "families": r["families"], "kept": []})
        c["kept"].append(r["kept"] / r["families"])
    return list(out.values())
