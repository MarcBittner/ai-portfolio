"""Root-cause analysis over an incident timeline. Correlation, timings and the post-incident review are
computed; the model only restates the result for non-technical readers."""
from __future__ import annotations

WINDOW_MIN = 120
BASELINE_X = 5
MIN_SCORE = 0.5

INCIDENTS = {
    "sso-device-trust": {
        "title": "Google sign-in fails with 'device not trusted' for Mac users",
        "events": [
            {"id": "E1", "t": "08:15", "kind": "change", "system": "mdm", "cohort": "macos14",
             "text": "Renewed the device certificate profile for the macOS 14 cohort"},
            {"id": "E2", "t": "08:30", "kind": "change", "system": "slack", "cohort": "all",
             "text": "Changed message retention for a channel group"},
            {"id": "E3", "t": "08:52", "kind": "metric", "system": "okta", "cohort": "macos14",
             "value": 41, "baseline": 2, "text": "SSO failures per minute"},
            {"id": "E4", "t": "08:58", "kind": "alert", "system": "okta", "cohort": "macos14",
             "text": "Device-trust check failing"},
            {"id": "E5", "t": "09:04", "kind": "ticket", "system": "desk", "cohort": "macos14",
             "users": 12, "text": "12 tickets: cannot sign in, device not trusted"},
            {"id": "E6", "t": "09:10", "kind": "action", "system": "desk", "text": "Declared sev 2"},
            {"id": "E7", "t": "09:21", "kind": "action", "system": "mdm", "reverts": "E1",
             "text": "Rolled back the certificate profile"},
            {"id": "E8", "t": "09:27", "kind": "metric", "system": "okta", "cohort": "macos14",
             "value": 3, "baseline": 2, "text": "SSO failures per minute"},
        ],
        "affected_users": 38,
    },
    "calendar-sync-slow": {
        "title": "Calendar invites arrive 10 to 20 minutes late",
        "events": [
            {"id": "E1", "t": "03:10", "kind": "change", "system": "zoom", "cohort": "all",
             "text": "Updated the Zoom calendar integration"},
            {"id": "E2", "t": "10:05", "kind": "metric", "system": "google", "cohort": "all",
             "value": 25, "baseline": 3, "text": "Calendar delivery delay in minutes"},
            {"id": "E3", "t": "10:20", "kind": "ticket", "system": "desk", "cohort": "all", "users": 9,
             "text": "9 tickets: invites late"},
            {"id": "E4", "t": "10:50", "kind": "metric", "system": "google", "cohort": "all",
             "value": 4, "baseline": 3, "text": "Calendar delivery delay in minutes"},
        ],
        "affected_users": 60,
    },
}


def _m(t: str) -> int:
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def analyze(inc: dict) -> dict:
    ev = sorted(inc["events"], key=lambda e: _m(e["t"]))
    metrics = [e for e in ev if e["kind"] == "metric"]
    start = next((e for e in metrics if e["value"] >= BASELINE_X * e["baseline"]), None)
    if not start:
        return {"anomaly": None, "root_cause": None, "note": "no metric left its baseline"}
    t0 = _m(start["t"])
    cands = []
    for e in ev:
        if e["kind"] != "change":
            continue
        gap = t0 - _m(e["t"])
        if gap < 0 or gap > WINDOW_MIN:
            continue
        prox = 1 - gap / WINDOW_MIN
        scope = 1.0 if e.get("cohort") == start.get("cohort") and e["cohort"] != "all" else (
            0.4 if e.get("cohort") == "all" else 0.0)
        cands.append({"id": e["id"], "text": e["text"], "gap_min": gap,
                      "score": round(0.4 * prox + 0.6 * scope, 2)})
    cands.sort(key=lambda c: -c["score"])
    top = cands[0] if cands and cands[0]["score"] >= MIN_SCORE else None
    alert = next((e for e in ev if e["kind"] == "alert" and _m(e["t"]) >= t0), None)
    ticket = next((e for e in ev if e["kind"] == "ticket" and _m(e["t"]) >= t0), None)
    first_signal = min((e for e in (alert, ticket) if e), key=lambda e: _m(e["t"]), default=None)
    rev = next((e for e in ev if e["kind"] == "action" and e.get("reverts")), None)
    rec = next((e for e in metrics if _m(e["t"]) > t0 and e["value"] <= 2 * e["baseline"]), None)
    return {
        "anomaly": {"event": start["id"], "time": start["t"], "text": start["text"],
                    "peak": start["value"], "baseline": start["baseline"], "cohort": start.get("cohort")},
        "candidates": cands,
        "root_cause": top,
        "detected_after_min": (_m(first_signal["t"]) - t0) if first_signal else None,
        "detected_by": first_signal["id"] if first_signal else None,
        "mitigation": {"event": rev["id"], "reverts": rev["reverts"], "time": rev["t"]} if rev else None,
        "recovered": {"event": rec["id"], "time": rec["t"]} if rec else None,
        "duration_min": (_m(rec["t"]) - t0) if rec else None,
        "confirmed": bool(top and rev and rev["reverts"] == top["id"] and rec),
    }


def review(inc: dict, a: dict) -> dict:
    """Post-incident review: every line is derived from the analysis or the timeline."""
    ev = {e["id"]: e for e in inc["events"]}
    rc = a.get("root_cause")
    items = []
    if rc:
        e = ev[rc["id"]]
        if e["system"] == "mdm":
            items.append({"owner": "TechOps", "action": "roll MDM profile changes out to a 5% canary cohort first"})
        items.append({"owner": "TechOps",
                      "action": f"add a pre-change check for the {e['cohort']} cohort and link the change record"})
    else:
        items.append({"owner": "TechOps", "action": "collect more data before changing anything: "
                      "no change in the preceding window explains the metric"})
    if a.get("detected_after_min") is not None and a["detected_after_min"] >= 5:
        items.append({"owner": "TechOps", "action": f"alert on the per-cohort failure rate: it took "
                      f"{a['detected_after_min']} min to notice"})
    if a.get("mitigation") is None and a.get("recovered"):
        items.append({"owner": "TechOps", "action": "the metric recovered without a recorded action: "
                      "find out why before closing"})
    return {
        "title": inc["title"],
        "impact": f"about {inc['affected_users']} people; metric peaked at {a['anomaly']['peak']} "
                  f"(baseline {a['anomaly']['baseline']})" if a.get("anomaly") else "none measured",
        "root_cause": (f"{rc['id']}: {rc['text']} ({rc['gap_min']} min before the first anomaly, score {rc['score']})"
                       if rc else "undetermined: no change in the preceding "
                       f"{WINDOW_MIN} minutes matches the affected cohort"),
        "confirmed": a.get("confirmed", False),
        "timeline": [f"{e['t']} {e['id']} {e['text']}" for e in sorted(inc["events"], key=lambda e: _m(e["t"]))],
        "actions": items,
    }
