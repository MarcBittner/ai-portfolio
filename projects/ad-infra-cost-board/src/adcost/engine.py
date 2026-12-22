"""Money math. Every number on the board is computed here from the records in data.py."""
from . import data

LAST = len(data.MONTHS) - 1
PLAN_DISCOUNT = 0.28
OKR_TARGET = 60000
STATES = ["found", "agreed", "in progress", "verified"]
VERIFY_THRESHOLD = 0.75


def cost_by(items, key, month=LAST):
    out = {}
    for it in items:
        name = it[key] if it["tagged"] else "Unallocated"
        out[name] = out.get(name, 0) + it["monthly"][month]
    return dict(sorted(out.items(), key=lambda kv: (kv[0] == "Unallocated", -kv[1])))


def total(items, month=LAST):
    return sum(it["monthly"][month] for it in items)


def tagged_pct(items):
    t = total(items)
    return round(100 * sum(it["monthly"][LAST] for it in items if it["tagged"]) / t, 1) if t else 0.0


def unit_costs(items):
    """Dollars per million ad decisions, per service, November against June."""
    rows = []
    for service, (team, june, decisions) in data.SERVICES.items():
        mine = [it for it in items if it["tagged"] and it["service"] == service]
        now, then = total(mine), total(mine, 0)
        rows.append({"service": service, "team": team, "cost": now, "decisions_m": decisions,
                     "per_million": round(now / decisions, 2),
                     "per_million_june": round(then / june, 2)})
    return rows


def commitment(usage, hourly_commit):
    """A committed spend of C dollars an hour covers C / (1 - discount) of on-demand usage, used or not."""
    covers = hourly_commit / (1 - PLAN_DISCOUNT)
    on_demand = sum(usage)
    covered = sum(min(u, covers) for u in usage)
    cost = hourly_commit * len(usage) + (on_demand - covered)
    return {"hourly_commit": round(hourly_commit, 2), "on_demand": round(on_demand), "cost": round(cost),
            "saving": round(on_demand - cost),
            "coverage_pct": round(100 * covered / on_demand, 1) if on_demand else 0.0,
            "utilisation_pct": round(100 * covered / (covers * len(usage)), 1) if covers else 0.0,
            "unused": round((covers * len(usage) - covered) * (1 - PLAN_DISCOUNT))}


def best_commitment(usage, coverage_min, coverage_max):
    """Largest saving whose coverage stays inside the standard."""
    options = (commitment(usage, c) for c in range(int(max(usage)) + 1))
    inside = [o for o in options if coverage_min <= o["coverage_pct"] <= coverage_max]
    return max(inside, key=lambda o: o["saving"]) if inside else None


def measured(finding, items):
    """Saving shown by the meter after the change: the old run rate less the new one."""
    it = next(i for i in items if i["id"] == finding["resource_id"])
    return max(it["monthly"][LAST] - finding["after_run_rate"], 0)


def findings():
    return [{"id": i, "title": t, "resource_id": r, "evidence": e, "fix": f, "estimate": est,
             "after_run_rate": after, "state": "found", "realised": None, "note": ""}
            for i, t, r, e, f, est, after in data.FINDINGS]


def advance(finding, items):
    if finding["state"] == "verified":
        raise ValueError("already verified")
    nxt = STATES[STATES.index(finding["state"]) + 1]
    if nxt != "verified":
        finding.update(state=nxt, note="")
        return finding
    got = measured(finding, items)
    if got < VERIFY_THRESHOLD * finding["estimate"]:
        finding.update(state="in progress", realised=got,
                       note=f"Meter shows ${got:,} of ${finding['estimate']:,} expected. Not counted. Back with the team.")
        return finding
    finding.update(state="verified", realised=got, note="Confirmed by the meter.")
    return finding


def savings_summary(found):
    return {"target": OKR_TARGET,
            "verified": sum(f["realised"] for f in found if f["state"] == "verified"),
            "in_flight": sum(f["estimate"] for f in found if f["state"] in ("agreed", "in progress")),
            "not_started": sum(f["estimate"] for f in found if f["state"] == "found")}


def executive_summary(items, found, best, violations_open):
    s = savings_summary(found)
    units = unit_costs(items)
    worst = max(units, key=lambda u: u["per_million"] / u["per_million_june"])
    change = round(100 * (total(items) / total(items, 0) - 1), 1)
    open_f = sorted((f for f in found if f["state"] != "verified"), key=lambda f: -f["estimate"])[:3]
    lines = [
        f"Ad platform spend was ${total(items):,} in November, up {change}% on June.",
        f"{tagged_pct(items)}% of it is tagged to a team. ${cost_by(items, 'team').get('Unallocated', 0):,} has no owner.",
        (f"{worst['service']} moved from ${worst['per_million_june']:.2f} to ${worst['per_million']:.2f} "
         "per million ad decisions since June, the steepest rise of any service."),
        f"Verified savings are ${s['verified']:,} a month against a ${s['target']:,} target, with ${s['in_flight']:,} in flight.",
    ]
    asks = [f"{f['title']}: ${f['estimate']:,} a month, {f['state']}." for f in open_f]
    if best:
        asks.append(f"Commit ${best['hourly_commit']:,.0f} an hour of compute: {best['coverage_pct']}% coverage, "
                    f"${best['saving']:,} a month below on demand.")
    if violations_open:
        asks.append(f"Block the hand-written change with {violations_open} standards failures until it uses the shared module.")
    return {"facts": lines, "recommendations": asks}
