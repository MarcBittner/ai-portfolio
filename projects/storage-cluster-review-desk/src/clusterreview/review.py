"""The review itself. Every figure on the page and in the report is computed here."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from math import ceil
from typing import Any

from . import data

FIT_DAYS = 14
HORIZON_DAYS = 30
HARDWARE_LEAD_DAYS = 45
MONTH_DAYS = 31


def slope_per_day(values: list[float]) -> float:
    ys = values[-FIT_DAYS:]
    mx = (len(ys) - 1) / 2
    my = sum(ys) / len(ys)
    return sum((x - mx) * (y - my) for x, y in enumerate(ys)) / sum((x - mx) ** 2 for x in range(len(ys)))


def forecast(cluster: str, metric: str) -> dict[str, Any]:
    label, unit, limit, places = data.METRICS[metric]
    values = data.series(cluster, metric)
    now, slope = values[-1], slope_per_day(values)
    days = None
    if now >= limit:
        status = "paging"
    else:
        # a slope under 0.3% of the limit per day is treated as noise
        if slope > limit * 0.002:
            days = ceil((limit - now) / slope)
        horizon = HARDWARE_LEAD_DAYS if metric == "disk_used" else HORIZON_DAYS
        status = "developing" if days is not None and days <= horizon else "steady"
    return {
        "cluster": cluster, "metric": metric, "label": label, "unit": unit, "limit": limit,
        "now": round(now, places), "per_day": round(slope, 2), "days_to_limit": days,
        "status": status, "series": values,
    }


def signals() -> list[dict[str, Any]]:
    found = [forecast(c.name, m) for c in data.CLUSTERS for m in data.METRICS]
    hot = [f for f in found if f["status"] != "steady"]
    return sorted(hot, key=lambda f: (f["status"] != "paging", f["days_to_limit"] or 0))


def escalation(f: dict[str, Any]) -> str:
    owner = next(c.owner for c in data.CLUSTERS if c.name == f["cluster"])
    if f["metric"] == "disk_used":
        by = f["days_to_limit"] - HARDWARE_LEAD_DAYS
        when = f"hardware order is already {-by} days late" if by < 0 else f"order hardware within {by} days"
        return f"Capacity Planning and {owner}: {when} ({HARDWARE_LEAD_DAYS} day lead time)."
    if f["status"] == "paging":
        return f"{owner}: on-call is already paged. Check it has an owner and an incident record."
    return f"{owner}: open a problem ticket now, {f['days_to_limit']} days before the pager would fire."


def sla() -> list[dict[str, Any]]:
    elapsed = data.AS_OF.day
    out = []
    for c in data.CLUSTERS:
        used = sum(i.impact_min for i in data.INCIDENTS if i.cluster == c.name)
        budget = MONTH_DAYS * 1440 * (1 - c.sla / 100)
        projected = used * MONTH_DAYS / elapsed
        state = "breached" if used > budget else "at risk" if projected > budget * 0.8 else "within"
        out.append({
            "cluster": c.name, "sla": c.sla, "downtime_min": round(used, 1), "budget_min": round(budget, 1),
            "projected_min": round(projected, 1), "state": state,
        })
    return out


def action_plans() -> list[dict[str, Any]]:
    by_cause: dict[str, list[data.Incident]] = defaultdict(list)
    for i in data.INCIDENTS:
        by_cause[i.cause].append(i)
    plans = []
    for cause, items in by_cause.items():
        if len(items) < 2:
            continue
        owner, due_in, action, check = data.ACTIONS[cause]
        plans.append({
            "cause": cause, "incidents": [i.id for i in items],
            "clusters": sorted({i.cluster for i in items}), "minutes": round(sum(i.impact_min for i in items), 1),
            "owner": owner, "due": (data.AS_OF + timedelta(days=due_in)).isoformat(),
            "action": action, "verified_when": check,
        })
    return sorted(plans, key=lambda p: -p["minutes"])


def max_drain(c: data.Cluster) -> int:
    return max(c.hosts - c.min_serving - c.unhealthy, 0)


def patch_plan(per_night: int) -> dict[str, Any]:
    clusters = {c.name: c for c in data.CLUSTERS}
    night: dict[str, int] = defaultdict(int)
    rows = []
    order = sorted(data.VULNS, key=lambda v: v.found + timedelta(days=data.DEADLINE_DAYS[v.severity]))
    for v in order:
        c = clusters[v.cluster]
        wave = min(per_night, max_drain(c))
        deadline = v.found + timedelta(days=data.DEADLINE_DAYS[v.severity])
        row = {
            "id": v.id, "title": v.title, "severity": v.severity, "cluster": v.cluster, "hosts": v.hosts,
            "deadline": deadline.isoformat(), "wave": wave, "capped": wave < per_night,
        }
        if wave == 0:
            rows.append(row | {"nights": None, "finish": None, "met": False})
            continue
        nights = ceil(v.hosts / wave)
        night[v.cluster] += nights
        finish = data.AS_OF + timedelta(days=night[v.cluster])
        rows.append(row | {"nights": nights, "finish": finish.isoformat(), "met": finish <= deadline})
    return {"per_night": per_night, "rows": rows, "missed": sum(not r["met"] for r in rows)}


def smallest_passing_wave() -> int | None:
    return next((n for n in range(1, max(c.hosts for c in data.CLUSTERS) + 1) if not patch_plan(n)["missed"]), None)


def runbook(cluster: str, per_night: int) -> str:
    c = next(c for c in data.CLUSTERS if c.name == cluster)
    wave = min(per_night, max_drain(c))
    return "\n".join([
        f"Patch wave, {cluster}: {wave} hosts (at least {c.min_serving} of {c.hosts} must keep serving)",
        f"1. Stop if any vault is rebuilding or fewer than {c.min_serving + wave} hosts are healthy.",
        "2. Drain each host at the load balancer: ipvsadm -e -t $VIP:443 -r $HOST:443 -g -w 0",
        "3. Wait until ipvsadm -Ln shows 0 active connections for the host.",
        "4. Patch and reboot with the fleet playbook, limited to this wave.",
        "5. Health check passes, then restore the weight: ipvsadm -e -t $VIP:443 -r $HOST:443 -g -w 1",
        "6. Watch upload latency for 15 minutes before the next wave. Roll back the wave if it rises.",
    ])


def overview(per_night: int = 4) -> list[dict[str, Any]]:
    hot = signals()
    budget = {s["cluster"]: s for s in sla()}
    patches = patch_plan(per_night)["rows"]
    out = []
    for c in data.CLUSTERS:
        warn = sum(1 for f in hot if f["cluster"] == c.name)
        late = sum(1 for r in patches if r["cluster"] == c.name and not r["met"])
        paging = any(f["cluster"] == c.name and f["status"] == "paging" for f in hot)
        state = budget[c.name]["state"]
        verdict = "act now" if paging or state == "breached" or late else "watch" if warn or state == "at risk" else "healthy"
        out.append({"cluster": c.name, "verdict": verdict, "warnings": warn, "sla_state": state, "late_patches": late})
    return out
