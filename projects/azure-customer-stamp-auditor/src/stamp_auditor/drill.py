"""Failover drill: RPO from replication lag, RTO from the step list, and the cheapest automation that fits."""

from __future__ import annotations

from typing import Any

from .checks import total_minutes
from .fleet import Stamp


def plan_automation(s: Stamp) -> dict[str, Any]:
    cur = total_minutes(s)
    picks: list[dict[str, Any]] = []
    cand = sorted((x for x in s.dr_steps if not x.automated and x.automation_saves > 0), key=lambda x: -x.automation_saves)
    for x in cand:
        if cur <= s.rto_target_min:
            break
        cur -= x.automation_saves
        picks.append({"step": x.name, "saves_min": x.automation_saves})
    return {"steps": picks, "plan_min_after": cur, "fits": cur <= s.rto_target_min}


def run(s: Stamp) -> dict[str, Any]:
    t, rows = 0, []
    for x in s.dr_steps:
        t += x.minutes
        rows.append({"step": x.name, "minutes": x.minutes, "elapsed_min": t, "automated": x.automated})
    rto_ok = bool(rows) and t <= s.rto_target_min
    rpo_ok = s.replication_lag_min <= s.rpo_target_min
    verdict = "pass" if rto_ok and rpo_ok else "fail"
    return {"customer": s.customer, "from": s.region, "to": s.dr_region or "(none)", "steps": rows,
            "rto_min": t, "rto_target_min": s.rto_target_min, "rto_ok": rto_ok,
            "rpo_min": s.replication_lag_min, "rpo_target_min": s.rpo_target_min, "rpo_ok": rpo_ok,
            "tested_days_ago": s.last_dr_test_days, "verdict": verdict,
            "automation": None if rto_ok else plan_automation(s)}
