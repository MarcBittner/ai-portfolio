"""Synthetic corporate fleet: 245 devices across Windows, macOS and Linux with injected failure cohorts.

`truth` is the cause the generator injected. The diagnosis code never reads it; only the eval does.
"""

from __future__ import annotations

import random

INTERVAL_H = 1
FRESH_H = 4

OS_VERSION = {"windows": "10.0.22631", "macos": "14.5", "linux": "22.04"}
TEAMS = ["engineering", "support", "sales", "finance", "design"]


def _log(kind: str, d: dict) -> list[str]:
    h = d["host"]
    if kind == "enroll_secret_rejected":
        return [f"{h} orbit[411]: enroll request to fleet.corp.example failed: 401 invalid enroll secret",
                f"{h} orbit[411]: package built {d['pkg_built']}; secret rotated since",
                f"{h} orbit[411]: retrying in 300s"]
    if kind == "tls_inspection":
        return [f"{h} orbit: POST /api/osquery/enroll: x509: certificate signed by unknown authority",
                f"{h} orbit: egress via {d['segment']} inspecting proxy; fleet CA not in trust store"]
    if kind == "agent_stopped":
        return [f"{h} systemd[1]: orbit.service: Failed with result 'exit-code'",
                f"{h} systemd[1]: orbit.service: Start request repeated too quickly",
                f"{h} systemd[1]: Failed to start Fleet desktop agent"]
    if kind == "mdm_conflict":
        return [f"policy 'disk-encryption' on {h} flipped {d['flaps']} times in 7d",
                f"{h}: FileVault enforcement set by {d['mdm']} and by fleet; the two disagree"]
    if kind == "stale_query":
        return [f"{h} osqueryd: query 'installed-software' exceeded watchdog limit (60s), results dropped",
                f"{h} osqueryd: distributed read ok, scheduled results last sent {d['results_age_h']}h ago"]
    if kind == "expected_offline":
        return [f"{h}: no check-in for {d['last_seen_h']}h", f"{h}: HR record: leave of absence"]
    if kind == "ghost_record":
        return [f"{h}: no check-in for {d['last_seen_h']}h", f"{h}: serial not found in the identity or HR inventory"]
    if kind == "pending_migration":
        return [f"{h}: managed by {d['mdm']}; no fleet agent installed"]
    return [f"{h} orbit: checked in ok, results current"]


def build() -> list[dict]:
    rng = random.Random(7)
    plan = (["enroll_secret_rejected"] * 8 + ["tls_inspection"] * 9 + ["agent_stopped"] * 7 + ["mdm_conflict"] * 10
            + ["stale_query"] * 6 + ["expected_offline"] * 12 + ["ghost_record"] * 5 + ["pending_migration"] * 14)
    os_for = {"enroll_secret_rejected": "macos", "tls_inspection": "windows", "agent_stopped": "linux", "mdm_conflict": "macos",
              "stale_query": "windows", "ghost_record": "windows"}
    healthy_n = 245 - len(plan)
    plan += ["healthy"] * healthy_n
    devices = []
    healthy_os = ["windows"] * 55 + ["macos"] * 45 + ["linux"] * 24
    rng.shuffle(healthy_os)
    hi = 0
    for i, kind in enumerate(plan):
        if kind in os_for:
            os_ = os_for[kind]
        elif kind == "healthy":
            os_ = healthy_os[hi % len(healthy_os)]
            hi += 1
        else:
            os_ = rng.choice(["windows", "macos", "macos", "linux"])
        mdm = {"windows": "intune", "macos": "jamf", "linux": "ansible"}[os_]
        segment = "branch-proxy" if kind == "tls_inspection" else rng.choice(["hq", "remote", "remote", "vpn"])
        d = {
            "id": f"D{i + 1:03d}", "host": f"{os_[:3]}-{rng.randrange(1000, 9999)}", "os": os_, "os_version": OS_VERSION[os_],
            "team": rng.choice(TEAMS), "segment": segment, "mdm": mdm, "in_inventory": kind != "ghost_record",
            "hr_status": "leave" if kind == "expected_offline" else ("retired" if kind == "ghost_record" else "active"),
            "agent_installed": kind != "pending_migration", "fleet_enrolled": kind not in ("enroll_secret_rejected", "tls_inspection", "pending_migration"),
            "agent_version": "1.31.0" if kind != "enroll_secret_rejected" else "1.24.2",
            "last_seen_h": rng.choice([0, 0, 0, 1]), "results_age_h": rng.choice([0, 0, 1, 1, 2]), "flaps": rng.choice([0, 0, 1, 2]),
            "encrypted": rng.random() > 0.04, "pkg_built": "2026-05-02", "truth": kind,
        }
        if kind in ("enroll_secret_rejected", "tls_inspection"):
            d["last_seen_h"] = None
            d["results_age_h"] = None
        elif kind == "agent_stopped":
            d["last_seen_h"] = rng.randrange(150, 400)
            d["results_age_h"] = d["last_seen_h"] + 1
        elif kind == "mdm_conflict":
            d["flaps"] = rng.randrange(8, 20)
        elif kind == "stale_query":
            d["results_age_h"] = rng.randrange(48, 120)
        elif kind in ("expected_offline", "ghost_record"):
            d["last_seen_h"] = rng.randrange(200, 700)
            d["results_age_h"] = d["last_seen_h"] + 1
        elif kind == "pending_migration":
            d["last_seen_h"] = None
            d["results_age_h"] = None
        d["log"] = _log(kind, d)
        devices.append(d)
    return devices


FLEET: list[dict] = build()
BY_ID = {d["id"]: d for d in FLEET}
