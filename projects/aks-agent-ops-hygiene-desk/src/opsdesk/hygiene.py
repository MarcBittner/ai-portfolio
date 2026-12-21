"""Duty 3: patching, CVE remediation, secrets rotation, dependency and maintenance hygiene, as a dated plan."""
from __future__ import annotations

from .fleet import CVES, DEPS, MAINTENANCE, SECRETS, SLA_DAYS

ORDER = {"overdue": 0, "due_soon": 1, "ok": 2}


def state(left: int, soon: int) -> str:
    return "overdue" if left < 0 else "due_soon" if left <= soon else "ok"


def cve_rows(day: int = 0) -> list[dict]:
    rows = []
    for c in CVES:
        left = SLA_DAYS[c["severity"]] - (c["age_days"] + day)
        rows.append({**c, "age_days": c["age_days"] + day, "sla_days": SLA_DAYS[c["severity"]], "days_left": left, "state": state(left, 7)})
    return sorted(rows, key=lambda r: (ORDER[r["state"]], r["days_left"]))


def secret_rows(day: int = 0) -> list[dict]:
    rows = []
    for s in SECRETS:
        left = s["max_days"] - (s["age_days"] + day)
        rows.append({**s, "age_days": s["age_days"] + day, "days_left": left, "state": state(left, 14)})
    return sorted(rows, key=lambda r: (ORDER[r["state"]], r["days_left"]))


def maintenance_rows(day: int = 0) -> list[dict]:
    rows = [{**m, "due_in_days": m["due_in_days"] - day, "state": state(m["due_in_days"] - day, 7)} for m in MAINTENANCE]
    return sorted(rows, key=lambda r: r["due_in_days"])


def plan(day: int = 0) -> list[dict]:
    items = []
    for c in cve_rows(day):
        if c["state"] != "ok":
            items.append({"kind": "cve", "id": c["id"], "state": c["state"], "left": c["days_left"], "do": f"{c['fix']} ({c['severity']}, {c['workload']})", "window": "next release train" if c["severity"] in ("critical", "high") else "monthly sweep"})
    for s in secret_rows(day):
        if s["state"] != "ok":
            items.append({"kind": "secret", "id": s["id"], "state": s["state"], "left": s["days_left"], "do": f"rotate: {s['rotation']}; consumers {', '.join(s['consumers'])}", "window": "low-traffic window"})
    for m in maintenance_rows(day):
        if m["state"] != "ok":
            items.append({"kind": "maintenance", "id": m["id"], "state": m["state"], "left": m["due_in_days"], "do": f"{m['what']} ({m['why']})", "window": f"{m['window_hours']} h change window"})
    return sorted(items, key=lambda i: (ORDER[i["state"]], i["left"]))


def summary(day: int = 0) -> dict:
    cves, secrets, maint = cve_rows(day), secret_rows(day), maintenance_rows(day)
    return {"day": day, "cves": cves, "secrets": secrets, "maintenance": maint, "deps": DEPS, "plan": plan(day),
            "counts": {"cve_overdue": sum(c["state"] == "overdue" for c in cves), "secret_overdue": sum(s["state"] == "overdue" for s in secrets), "plan_items": len(plan(day))}}
