from __future__ import annotations

import copy
import hashlib

from .slo import PAGE, SERVICES, TICKET

ENVS = {"dev": {"project": "pay-dev-4821", "target_delta": -0.4, "notify": "chat-dev"}, "prod": {"project": "pay-prod-1093", "target_delta": 0.0, "notify": "pagerduty-payments"}}
DRIFT = {
    "none": "Console and code agree.",
    "console-edit": "During an incident someone loosened the page alert in the console and never wrote it back.",
    "orphan-policy": "A one-off alert policy for a retired service still exists in the project.",
}


def desired(env: str) -> list[dict]:
    e = ENVS[env]
    out = []
    for sid, cfg in SERVICES.items():
        goal = round((cfg["target"] + e["target_delta"]) / 100, 5)
        out.append({"kind": "google_monitoring_slo", "name": f"{sid}-availability", "service": sid, "goal": goal})
        for sev, w in (("page", PAGE), ("ticket", TICKET)):
            out.append({"kind": "google_monitoring_alert_policy", "name": f"{sid}-burn-{sev}", "service": sid, "long_h": w["long"], "short_h": w["short"],
                        "threshold": w["burn"], "channel": e["notify"] if sev == "page" else "chat-tickets"})
    return out


def render_hcl(env: str) -> str:
    e = ENVS[env]
    lines = [f'# environment: {env}', f'provider "google" {{ project = "{e["project"]}" }}', ""]
    for r in desired(env):
        if r["kind"] == "google_monitoring_slo":
            lines += [f'resource "google_monitoring_slo" "{r["name"].replace("-", "_")}" {{',
                      f'  service      = google_monitoring_custom_service.{r["service"].replace("-", "_")}.service_id',
                      f'  slo_id       = "{r["name"]}"', f'  goal         = {r["goal"]}', '  rolling_period_days = 30', '}', ""]
        else:
            lines += [f'resource "google_monitoring_alert_policy" "{r["name"].replace("-", "_")}" {{',
                      f'  display_name = "{r["name"]}"',
                      f'  # burn rate >= {r["threshold"]} over {r["long_h"]}h and {r["short_h"]}h',
                      f'  notification_channels = [var.channel_{r["channel"].replace("-", "_")}]', '}', ""]
    return "\n".join(lines)


def fingerprint(env: str) -> str:
    return hashlib.sha256(render_hcl(env).encode()).hexdigest()[:12]


def live_state(env: str, scenario: str) -> list[dict]:
    live = copy.deepcopy(desired(env))
    if scenario == "console-edit":
        for r in live:
            if r["name"] == "card-authorization-burn-page":
                r["threshold"] = 36.0
    elif scenario == "orphan-policy":
        live.append({"kind": "google_monitoring_alert_policy", "name": "legacy-wallet-latency", "service": "legacy-wallet", "long_h": 1, "short_h": 1, "threshold": 5.0, "channel": "chat-dev"})
    return live


def plan(env: str, scenario: str) -> dict:
    want = {r["name"]: r for r in desired(env)}
    live = {r["name"]: r for r in live_state(env, scenario)}
    changes = []
    for name, r in live.items():
        if name not in want:
            changes.append({"action": "destroy", "resource": name, "why": "exists in the project, not in code", "risk": "low"})
        elif r != want[name]:
            diff = {k: [r[k], want[name][k]] for k in r if r[k] != want[name][k]}
            changes.append({"action": "update", "resource": name, "diff": diff, "why": "live value differs from code", "risk": "high" if "threshold" in diff or "goal" in diff else "low"})
    for name in want:
        if name not in live:
            changes.append({"action": "create", "resource": name, "why": "in code, missing live", "risk": "low"})
    return {"env": env, "scenario": scenario, "note": DRIFT[scenario], "changes": changes, "fingerprint": fingerprint(env), "clean": not changes}


def policy_check(env: str) -> list[str]:
    res = desired(env)
    problems = []
    for sid in SERVICES:
        names = {r["name"] for r in res if r["service"] == sid}
        for need in (f"{sid}-availability", f"{sid}-burn-page", f"{sid}-burn-ticket"):
            if need not in names:
                problems.append(f"{sid}: missing {need}")
    return problems
