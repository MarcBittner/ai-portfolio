"""Population state and per-device diagnosis. Rules read only observable fields and log text."""

from __future__ import annotations

from .data import FLEET, FRESH_H

CAUSES = {
    "enroll_secret_rejected": "agent installed from an old package; the fleet server rejects its enroll secret",
    "tls_inspection": "an inspecting proxy re-signs TLS and the agent does not trust the fleet CA",
    "agent_stopped": "the agent service crashed and is not restarting",
    "mdm_conflict": "two management tools enforce the same setting and fight each other",
    "stale_query": "the agent checks in but a scheduled query times out, so its results are stale",
    "expected_offline": "device is offline for a known reason (leave of absence); not a fault",
    "ghost_record": "record for a device that is no longer in the identity or HR inventory",
    "pending_migration": "still managed only by the incumbent tool; no fleet agent yet",
    "healthy": "checking in with fresh results",
}

STATE = {
    "healthy": "healthy",
    "enroll_secret_rejected": "unhealthy", "tls_inspection": "unhealthy", "agent_stopped": "unhealthy",
    "mdm_conflict": "unreliable", "stale_query": "unreliable",
    "expected_offline": "missing-expected", "pending_migration": "not-migrated", "ghost_record": "out-of-scope",
}

ACTION = {
    "enroll_secret_rejected": ("repackage with the current enroll secret and reinstall", "client platform"),
    "tls_inspection": ("push the fleet CA to the trust store or exempt the fleet host from inspection", "network + client platform"),
    "agent_stopped": ("restart the service, collect the crash log, pin the previous agent if it repeats", "client platform"),
    "mdm_conflict": ("assign the setting to one authority and remove it from the other", "client platform + endpoint security"),
    "stale_query": ("cap the query interval, add a path or WHERE constraint, re-run", "client platform"),
    "expected_offline": ("no action; exclude from freshness until the leave ends", "none"),
    "ghost_record": ("remove the fleet record; confirm the device was retired", "IT asset management"),
    "pending_migration": ("schedule in a later rollout wave", "client platform"),
    "healthy": ("none", "none"),
}

REMEDIABLE = {"enroll_secret_rejected", "tls_inspection", "agent_stopped", "mdm_conflict", "stale_query"}


def diagnose(d: dict) -> dict:
    """Return the cause, the evidence references that support it and the first rule that fired."""
    text = " ".join(d["log"]).lower()
    ev = lambda *refs: list(refs)  # noqa: E731
    if not d["in_inventory"]:
        cause, ev_ = "ghost_record", ev("field:in_inventory=false", "log:1")
    elif not d["agent_installed"]:
        cause, ev_ = "pending_migration", ev("field:agent_installed=false")
    elif not d["fleet_enrolled"] and "401" in text:
        cause, ev_ = "enroll_secret_rejected", ev("log:0", f"field:agent_version={d['agent_version']}")
    elif not d["fleet_enrolled"] and "x509" in text:
        cause, ev_ = "tls_inspection", ev("log:0", f"field:segment={d['segment']}")
    elif d["hr_status"] == "leave" and (d["last_seen_h"] or 0) > 168:
        cause, ev_ = "expected_offline", ev("log:1", f"field:last_seen_h={d['last_seen_h']}")
    elif (d["last_seen_h"] or 0) > 72:
        cause, ev_ = "agent_stopped", ev("log:0", f"field:last_seen_h={d['last_seen_h']}")
    elif (d["results_age_h"] or 0) > 4 * FRESH_H and (d["last_seen_h"] or 0) <= 2:
        cause, ev_ = "stale_query", ev("log:0", f"field:results_age_h={d['results_age_h']}")
    elif d["flaps"] >= 6:
        cause, ev_ = "mdm_conflict", ev("log:0", f"field:flaps={d['flaps']}")
    else:
        cause, ev_ = "healthy", ev("log:0")
    action, owner = ACTION[cause]
    return {"id": d["id"], "cause": cause, "state": STATE[cause], "meaning": CAUSES[cause], "evidence": ev_, "action": action, "owner": owner}


def resolve(d: dict, ref: str) -> str:
    kind, _, rest = ref.partition(":")
    if kind == "log":
        i = int(rest)
        return d["log"][i] if i < len(d["log"]) else ""
    key = rest.split("=")[0]
    return f"{key} = {d.get(key)}"


def population(devices: list[dict] | None = None) -> dict:
    """Trustworthy denominators: devices the identity inventory says should exist vs what the fleet server reports."""
    devs = devices or FLEET
    diags = [diagnose(d) for d in devs]
    expected = [d for d in devs if d["in_inventory"]]
    states: dict[str, int] = {}
    causes: dict[str, int] = {}
    for x in diags:
        states[x["state"]] = states.get(x["state"], 0) + 1
        causes[x["cause"]] = causes.get(x["cause"], 0) + 1
    enrolled = [d for d in expected if d["fleet_enrolled"] and d["agent_installed"]]
    fresh = [d for d in enrolled if d["results_age_h"] is not None and d["results_age_h"] <= FRESH_H]
    return {
        "records_in_fleet_console": sum(1 for d in devs if d["agent_installed"]),
        "expected_devices": len(expected),
        "ghost_records": causes.get("ghost_record", 0),
        "enrolled": len(enrolled),
        "enrollment_pct": round(100 * len(enrolled) / len(expected), 1),
        "fresh": len(fresh),
        "freshness_pct": round(100 * len(fresh) / len(enrolled), 1),
        "healthy": states.get("healthy", 0),
        "states": states,
        "causes": causes,
    }


def cohorts(devices: list[dict] | None = None) -> list[dict]:
    """Group non-healthy devices by (os, cause) so a fix is planned once per cohort."""
    out: dict[tuple, list[str]] = {}
    for d in devices or FLEET:
        x = diagnose(d)
        if x["cause"] != "healthy":
            out.setdefault((d["os"], x["cause"]), []).append(d["id"])
    return [{"os": o, "cause": c, "state": STATE[c], "n": len(v), "ids": v, "action": ACTION[c][0], "owner": ACTION[c][1]}
            for (o, c), v in sorted(out.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
