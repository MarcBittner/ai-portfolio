"""Read-only investigation tools over one scenario. Every result has an evidence id that resolves back to the same data."""

from __future__ import annotations

from statistics import mean

from .telemetry import Scenario

SERIES_LABEL = {
    "p99_ms": "order p99 latency (ms)", "p99_old": "p99 on previous version (ms)", "p99_new": "p99 on newest version (ms)",
    "err_pct": "order error rate (%)", "cpu_pct": "matching-engine CPU (%)", "ws_conn_pct": "ws-edge connection use (%)",
    "kafka_lag": "order-events consumer lag (msgs)", "dep_err_pct": "settlement gateway errors (%)",
    "dep_p99_ms": "settlement gateway p99 (ms)", "probe_err_pct": "synthetic probe failures (%)",
    "replicas": "matching-engine replicas", "hpa_max": "autoscaler max replicas",
}


def window(s: Scenario) -> tuple[int, int]:
    return s.ta - 3, s.ta


def metric(s: Scenario, name: str) -> dict:
    vals = s.series[name]
    lo, hi = window(s)
    base_vals = vals[: s.ta - 15]
    base, inc = mean(base_vals), mean(vals[lo : hi + 1])
    ratio = inc / max(base, 0.01)
    onset = None
    for t in range(len(base_vals), hi + 1):
        if all(vals[u] > max(base, 0.01) * 1.5 for u in range(t, min(t + 3, hi + 1))) and t + 2 <= hi:
            onset = t
            break
    label = SERIES_LABEL[name]
    return {
        "eid": f"metric:{name}", "kind": "metric", "series": name, "label": label, "baseline": round(base, 2), "incident": round(inc, 2),
        "ratio": round(ratio, 2), "onset": onset, "points": [round(v, 2) for v in vals[max(0, s.ta - 30) : s.ta + 1]], "first_minute": max(0, s.ta - 30),
        "summary": f"{label}: baseline {base:.1f}, incident window {inc:.1f} ({ratio:.1f}x)" + (f", onset minute {onset}" if onset is not None else ""),
    }


def deploys(s: Scenario) -> dict:
    ds = [{"t": e["t"], "service": e["service"], "version": e["version"], "minutes_before_alert": s.ta - e["t"], "note": e["note"]} for e in s.events if e["type"] == "deploy"]
    text = "; ".join(f"{d['service']} {d['version']} at minute {d['t']} ({d['minutes_before_alert']} min before the alert)" for d in ds) or "none"
    return {"eid": "events:deploys", "kind": "events", "deploys": ds, "summary": f"Deploys in the last 90 min: {text}"}


def manual_changes(s: Scenario) -> dict:
    ms = [e for e in s.events if e["type"] == "manual_change"]
    return {"eid": "events:manual", "kind": "events", "changes": ms, "summary": "Manual cluster changes: " + ("; ".join(f"{e['service']} at minute {e['t']}: {e['note']}" for e in ms) or "none")}


def maintenance(s: Scenario) -> dict:
    cover = [e for e in s.events if e["type"] == "maintenance" and e["t"] <= s.ta <= e["t"] + e.get("duration_min", 0)]
    text = "; ".join(f"{e['service']} {e['note']} (minute {e['t']} for {e['duration_min']} min)" for e in cover) or "none covering the alert"
    return {"eid": "events:maintenance", "kind": "events", "covering": cover, "summary": f"Maintenance windows: {text}"}


def logs(s: Scenario, pattern: str) -> dict:
    hits = [row for row in s.logs if pattern.lower() in row["text"].lower() and row["t"] <= s.ta]
    sample = hits[0]["text"] if hits else ""
    return {"eid": f"logs:{pattern}", "kind": "logs", "count": len(hits), "sample": sample, "lines": hits[:5], "summary": f"{len(hits)} log lines match '{pattern}'" + (f", e.g. {sample}" if sample else "")}


def terraform(s: Scenario) -> dict:
    scaling = any(("max_replicas" in ln or "min_replicas" in ln) for ln in s.tf_plan)
    return {"eid": "terraform:plan", "kind": "terraform", "lines": s.tf_plan, "scaling_drift": scaling,
            "summary": ("Terraform plan shows drift: " + s.tf_plan[1].strip()) if s.tf_plan else "Terraform plan is clean (no drift)"}


def alerts(s: Scenario) -> dict:
    fires = [t for t in s.alert_history if t <= s.ta]
    return {"eid": "alerts:history", "kind": "alerts", "fires": len(fires), "minutes": fires, "alert": s.alert,
            "summary": f"Alert {s.alert['name']} fired {len(fires)} time(s) in 90 min (threshold {s.alert['threshold']:g})"}


def resolve(s: Scenario, eid: str) -> dict:
    kind, _, arg = eid.partition(":")
    if kind == "metric" and arg in s.series:
        return metric(s, arg)
    if kind == "logs" and arg:
        return logs(s, arg)
    table = {"events:deploys": deploys, "events:manual": manual_changes, "events:maintenance": maintenance, "terraform:plan": terraform, "alerts:history": alerts}
    if eid in table:
        return table[eid](s)
    raise KeyError(eid)
