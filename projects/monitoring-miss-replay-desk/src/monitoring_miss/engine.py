"""Alarm replay, blind-spot analysis and graded alarm proposals. Everything here is deterministic."""

from __future__ import annotations

import math
import statistics
from typing import Any

from . import scenarios as sc

PRE = 45
Z_LIMIT = 6.0
Z_FOR = 3


def fires_at(values: list[float], threshold: float, for_min: int) -> int | None:
    run = 0
    for t, v in enumerate(values):
        run = run + 1 if v > threshold else 0
        if run >= for_min:
            return t
    return None


def episodes(values: list[float], threshold: float, for_min: int) -> int:
    run, n, active = 0, 0, False
    for v in values:
        run = run + 1 if v > threshold else 0
        if run >= for_min and not active:
            n, active = n + 1, True
        elif run == 0:
            active = False
    return n


def replay(scn: dict[str, Any], rules: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for r in rules:
        vals = scn["series"][r["metric"]]
        rows.append({**r, "fires_at": fires_at(vals, r["threshold"], r["for_min"]),
                     "peak": max(vals), "quiet_episodes": episodes(scn["quiet"][r["metric"]], r["threshold"], r["for_min"])})
    fired = [x["fires_at"] for x in rows if x["fires_at"] is not None]
    imp, ticket = scn["impact_start"], scn["ticket_min"]
    first = min(fired) if fired else None
    by = "alarm" if first is not None else "customer ticket"
    detected = first if first is not None else ticket
    return {"rules": rows, "impact_start": imp, "ticket_min": ticket, "detected_at": detected,
            "detected_by": by, "delay_min": None if imp is None or detected is None else detected - imp}


def _sigma(base: list[float]) -> tuple[float, float]:
    med = statistics.median(base)
    mad = statistics.median(abs(x - med) for x in base)
    return med, max(1.4826 * mad, 0.02 * abs(med), 0.25)


def onset(values: list[float]) -> int | None:
    med, sig = _sigma(values[:PRE])
    run = 0
    for t in range(PRE, len(values)):
        run = run + 1 if (values[t] - med) / sig > Z_LIMIT else 0
        if run >= Z_FOR:
            return t - Z_FOR + 1
    return None


def _round(x: float) -> float:
    return round(x, 1) if x < 10 else float(round(x))


def synthesize(scn: dict[str, Any], metric: str, for_min: int = 3) -> dict[str, Any]:
    quiet = scn["quiet"][metric]
    med, sig = _sigma(scn["series"][metric][:PRE])
    thr = _round(max(max(quiet) * 1.15, med + Z_LIMIT * sig))
    for _ in range(40):
        if episodes(quiet, thr, for_min) == 0:
            break
        thr = _round(thr * 1.1 + 0.1)
    return {"id": f"proposed-{metric}", "metric": metric, "threshold": thr, "for_min": for_min}


def grade(scn: dict[str, Any], rule: dict[str, Any]) -> dict[str, Any]:
    reasons = []
    if rule["metric"] not in sc.SIGNALS:
        return {"rule": rule, "accepted": False, "reasons": ["unknown metric"], "fires_at": None,
                "lead_min": None, "false_alarms": None}
    vals, quiet = scn["series"][rule["metric"]], scn["quiet"][rule["metric"]]
    f = fires_at(vals, rule["threshold"], rule["for_min"])
    fa = episodes(quiet, rule["threshold"], rule["for_min"])
    imp = scn["impact_start"]
    lead = None if f is None or imp is None else imp - f
    if f is None:
        reasons.append("would not have fired during the incident")
    elif lead is not None and lead <= 0:
        reasons.append("fires only after customers were already affected")
    if fa:
        reasons.append(f"{fa} false alarm(s) on the quiet day")
    return {"rule": rule, "accepted": not reasons, "reasons": reasons, "fires_at": f,
            "lead_min": lead, "false_alarms": fa}


def analyze(scn: dict[str, Any]) -> dict[str, Any]:
    rep = replay(scn, scn["rules"])
    by_metric: dict[str, list[dict[str, Any]]] = {}
    for r in rep["rules"]:
        by_metric.setdefault(r["metric"], []).append(r)
    imp = scn["impact_start"]
    items = []
    for m in sc.SIGNALS:
        o = onset(scn["series"][m])
        if o is None:
            continue
        rs = by_metric.get(m, [])
        if not rs:
            status = "blind"
        elif any(x["fires_at"] is not None for x in rs):
            status = "covered"
        else:
            status = "loose"
        item = {"metric": m, "label": sc.SIGNALS[m]["label"], "onset": o, "status": status,
                "minutes_before_impact": None if imp is None else imp - o, "peak": max(scn["series"][m])}
        if rs:
            item["rule"] = {"id": rs[0]["id"], "threshold": rs[0]["threshold"], "for_min": rs[0]["for_min"]}
        if status != "covered":
            item["proposal"] = grade(scn, synthesize(scn, m))
        items.append(item)
    items.sort(key=lambda x: x["onset"])
    gaps = [i for i in items if i["status"] != "covered"]
    return {"replay": rep, "signals": items, "earliest_gap": gaps[0]["metric"] if gaps else None}


def facts(scn: dict[str, Any], a: dict[str, Any]) -> str:
    rep = a["replay"]
    gap = next((i for i in a["signals"] if i["metric"] == a["earliest_gap"]), None)
    s = (f"Customer impact (p99 above {int(sc.IMPACT_LIMIT)} ms) began at minute {rep['impact_start']}. "
         f"Detection came at minute {rep['detected_at']} by {rep['detected_by']}, {rep['delay_min']} minutes after impact. ")
    if gap and "proposal" in gap:
        p = gap["proposal"]
        r = p["rule"]
        s += (f"The earliest signal to move was {gap['label']} at minute {gap['onset']}, {gap['minutes_before_impact']} minutes "
              f"before impact, with status {gap['status']}. Proposed alarm: {r['metric']} above {r['threshold']} for {r['for_min']} minutes "
              f"fires at minute {p['fires_at']}, {p['lead_min']} minutes before impact, with {p['false_alarms']} false alarms on a quiet day.")
    return s


def mean_fsum(xs: list[float]) -> float:
    return math.fsum(xs) / len(xs) if xs else 0.0
