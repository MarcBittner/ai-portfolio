"""Vendor spend and gross margin six months out; lever values in USD per month."""

from __future__ import annotations

import math

from . import data as d

HORIZON = 6


def project(growth_pct: float, months: int = HORIZON) -> dict:
    g = 1 + growth_pct / 100
    rows = []
    for v in d.VENDORS:
        later = v["spend"] * g ** (v["elasticity"] * months)
        levers = [{**lv, "usd": round(later * lv["pct"])} for lv in v["levers"]]
        rows.append({"id": v["id"], "name": v["name"], "now": v["spend"], "later": round(later), "levers": levers,
                     "lever_usd": sum(lv["usd"] for lv in levers)})
    rev_now, rev_later = d.REVENUE, d.REVENUE * g ** (d.REVENUE_ELASTICITY * months)
    cogs_now = math.fsum(v["spend"] for v in d.VENDORS) + d.OTHER_COGS
    cogs_later = math.fsum(r["later"] for r in rows) + d.OTHER_COGS * g ** (0.6 * months)
    gm_now, gm_later = 100 * (1 - cogs_now / rev_now), 100 * (1 - cogs_later / rev_later)
    saved = sum(r["lever_usd"] for r in rows)
    gm_after = 100 * (1 - (cogs_later - saved) / rev_later)
    return {"vendors": rows, "revenue_later": round(rev_later), "gm_now": round(gm_now, 1), "gm_later": round(gm_later, 1),
            "gm_after_levers": round(gm_after, 1), "lever_total": saved, "months": months}


def vendor(growth_pct: float, vid: str) -> dict | None:
    return next((r for r in project(growth_pct)["vendors"] if r["id"] == vid), None)


def facts(growth_pct: float, vid: str) -> list[dict]:
    p, v = project(growth_pct), vendor(growth_pct, vid)
    if v is None:
        return []
    out = [f"{v['name']} costs {v['now']} USD per month now and {v['later']} USD per month in {p['months']} months at {growth_pct:g} percent monthly growth"]
    out += [f"Lever: {lv['label']}, worth {lv['usd']} USD per month ({lv['kind']})" for lv in v["levers"]]
    out.append(f"Gross margin moves from {p['gm_now']} to {p['gm_later']} percent without action; the levers across all vendors recover it to {p['gm_after_levers']}")
    return [{"id": f"F{n}", "text": t} for n, t in enumerate(out, 1)]


def template(growth_pct: float, vid: str) -> str:
    v = vendor(growth_pct, vid)
    fs = facts(growth_pct, vid)
    top = max(v["levers"], key=lambda lv: lv["usd"])
    idx = next(i for i, lv in enumerate(v["levers"]) if lv is top) + 2
    return (f"Open the {v['name']} talks with the projected bill [F1]. Lead with the largest lever: {top['label'].lower()} [F{idx}]. "
            f"Gross margin is the stake [F{len(fs)}].")
