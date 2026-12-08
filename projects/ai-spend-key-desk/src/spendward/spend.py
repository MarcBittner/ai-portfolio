"""Cost, anomaly and waste findings. Every number here is computed, never modelled."""
from __future__ import annotations

from datetime import date, timedelta
from math import fsum
from statistics import median

from . import data

SPIKE_FACTOR = 2.0


def cost(row: dict) -> float:
    p = data.MODELS[row["model"]]
    return row["in_mtok"] * p["in"] + row["cached_mtok"] * p["cached"] + row["out_mtok"] * p["out"]


def by_key(rows: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in rows:
        out.setdefault(r["key"], []).append(r)
    return out


def month_total(rows: list[dict]) -> float:
    return round(fsum(cost(r) for r in rows), 2)


def daily_totals(rows: list[dict]) -> list[float]:
    days: dict[str, list[float]] = {}
    for r in rows:
        days.setdefault(r["day"], []).append(cost(r))
    return [round(fsum(days[d]), 2) for d in sorted(days)]


def _finding(kind, subject, severity, monthly, evidence, action):
    return {"id": f"{kind}:{subject}", "kind": kind, "subject": subject, "severity": severity,
            "monthly_usd": round(monthly), "evidence": evidence, "action": action}


def findings(keys: dict, rows: list[dict], offboarded: dict) -> list[dict]:
    out = []
    grouped = by_key(rows)
    for kid, k in keys.items():
        mine = grouped.get(kid, [])
        live = k["status"] == "active"
        if not live:
            continue
        if k["owner"] in offboarded:
            out.append(_finding("orphaned_key", kid, "critical", month_total(mine),
                                f"owner {k['owner']} left on {offboarded[k['owner']]} and the key is still active",
                                "revoke, then reissue to a current owner if the job still runs"))
        if k["monthly_limit"] is None:
            out.append(_finding("uncapped_key", kid, "high", 0, "no monthly limit",
                                "set a limit from the last 30 days plus 25%"))
        if not mine and k["expires"]:
            continue
        if not mine:
            out.append(_finding("unused_key", kid, "medium", 0, "no calls in 30 days", "retire it"))
            continue
        costs = [cost(r) for r in mine]
        base = median(costs[:-3])
        recent = fsum(costs[-3:]) / 3
        if recent > SPIKE_FACTOR * base:
            limited = sum(r["rate_limited"] for r in mine[-3:])
            out.append(_finding("spend_spike", kid, "critical", (recent - base) * 30,
                                f"last 3 days average ${recent:,.0f}/day against a ${base:,.0f} median; {limited:,} rate-limited calls (a retry loop looks like this)",
                                "alert the project owner, cap the daily rate, add backoff"))
        model = mine[0]["model"]
        p = data.MODELS[model]
        total_in = fsum(r["in_mtok"] + r["cached_mtok"] for r in mine)
        cached = fsum(r["cached_mtok"] for r in mine)
        total_out = fsum(r["out_mtok"] for r in mine)
        share = cached / total_in
        if total_in > 100 and share < 0.2:
            save = (0.6 - share) * total_in * (p["in"] - p["cached"])
            out.append(_finding("no_prompt_caching", kid, "medium", save,
                                f"{share:.0%} of {total_in:,.0f}M input tokens served from cache",
                                "put the fixed instructions first and mark them cacheable (assumes 60% hit rate)"))
        batch_save = 0.0
        if k["batchable"]:
            batch_save = month_total(mine) * data.BATCH_DISCOUNT
            out.append(_finding("batch_eligible", kid, "medium", batch_save,
                                "scheduled offline job paying on-demand prices",
                                f"move to the batch API ({data.BATCH_DISCOUNT:.0%} off)"))
        if model == "frontier-large" and total_out / total_in < 0.05:
            small = data.MODELS["small-fast"]
            cheaper = total_in * small["in"] + total_out * small["out"]
            out.append(_finding("model_oversized", kid, "medium", month_total(mine) - cheaper,
                                f"top model, but replies are {total_out / total_in:.1%} of input size (tagging-shaped work)",
                                "run the eval set on the small model and switch if it holds"))
    order = {"critical": 0, "high": 1, "medium": 2}
    return sorted(out, key=lambda f: (order[f["severity"]], -f["monthly_usd"]))


def savings_total(found: list[dict]) -> int:
    """One saving per key: overlapping fixes are not additive."""
    best: dict[str, int] = {}
    for f in found:
        if f["kind"] in ("no_prompt_caching", "batch_eligible", "model_oversized"):
            best[f["subject"]] = max(best.get(f["subject"], 0), f["monthly_usd"])
    return sum(best.values())


def commit_case(daily: list[float], discounts=((0, 0.0), (25_000, 0.05), (40_000, 0.10), (60_000, 0.15))) -> dict:
    """Price each monthly commit level against three demand scenarios; pay max(commit, discounted use)."""
    clean = sorted(daily)[: max(1, int(len(daily) * 0.9))]
    steady = fsum(clean) / len(clean) * 30
    scenarios = {"falls 30%": steady * 0.7, "steady": steady, "grows 40%": steady * 1.4}
    options = []
    for commit, disc in discounts:
        paid = {n: round(max(commit, v * (1 - disc))) for n, v in scenarios.items()}
        options.append({"commit": commit, "discount": disc, "paid": paid, "worst_regret": 0})
    for n in scenarios:
        best = min(o["paid"][n] for o in options)
        for o in options:
            o["worst_regret"] = max(o["worst_regret"], o["paid"][n] - best)
    pick = min(options, key=lambda o: (o["worst_regret"], o["commit"]))
    return {"steady_monthly": round(steady), "spike_days_excluded": len(daily) - len(clean),
            "scenarios": {n: round(v) for n, v in scenarios.items()}, "options": options,
            "recommended": pick["commit"], "discount": pick["discount"],
            "annual_saving_steady": round((steady - pick["paid"]["steady"]) * 12),
            "reason": "the smallest worst-case overpayment across falling, steady and growing demand"}


def renewals(today: date = data.TODAY) -> list[dict]:
    out = []
    for v in data.VENDORS:
        if not v["renewal"]:
            continue
        notice = date.fromisoformat(v["renewal"]) - timedelta(days=v["notice"])
        row = {"vendor": v["name"], "renewal": v["renewal"], "notice_by": notice.isoformat(),
               "days_left": (notice - today).days}
        if v["kind"] == "seat":
            keep = min(v["paid"], v["active"] + max(2, round(v["active"] * 0.05)))
            row |= {"monthly": v["paid"] * v["unit"], "seats": f"{v['active']} active of {v['paid']}",
                    "saving_monthly": round((v["paid"] - keep) * v["unit"]),
                    "ask": f"drop to {keep} seats at renewal" if keep < v["paid"] else "keep the seat count; ask for a multi-year price"}
        else:
            row |= {"monthly": v["monthly"], "seats": "reservation", "saving_monthly": 0,
                    "ask": "check utilisation before it auto-renews"}
        row["status"] = "notice window missed" if row["days_left"] < 0 else (
            "act now" if row["days_left"] <= 14 else "scheduled")
        out.append(row)
    return sorted(out, key=lambda r: r["days_left"])
