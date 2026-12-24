"""Monitoring standard by service tier, the checks against it, and the fix for each check."""

import copy

SEVERITIES = ["AVAILABILITY", "ERROR", "SLOWDOWN", "RESOURCE"]
MAX_DELAY = {
    1: {"AVAILABILITY": 0, "ERROR": 5, "SLOWDOWN": 10, "RESOURCE": 15},
    2: {"AVAILABILITY": 0, "ERROR": 15, "SLOWDOWN": 30, "RESOURCE": 30},
    3: {"AVAILABILITY": 5, "ERROR": 30, "SLOWDOWN": 60, "RESOURCE": 60},
}
TIER_SLO_FLOOR = {1: 99.9, 2: 99.5, 3: 99.0}


def required_target(svc):
    return max(TIER_SLO_FLOOR[svc["tier"]], svc["availability_target"])


def standard_config(svc):
    return {
        "zone": {"name": f"{svc['team']}-{svc['environment']}", "namespace": svc["namespace"],
                 "environment": svc["environment"]},
        "tags": {"owner": svc["team"], "tier": str(svc["tier"])},
        "alerting": {"delay_minutes": dict(MAX_DELAY[svc["tier"]]), "channel": svc["on_call_channel"]},
        "slo": {"target": required_target(svc), "window": "-30d"},
        "masking": list(svc["data_classes"]),
        "access": [{"group": svc["viewer_group"], "permission": "read"}],
    }


def _zone(svc, cfg):
    zone = cfg["zone"]
    if zone["namespace"] != svc["namespace"]:
        return f"Management zone selects namespace {zone['namespace']!r}, the service runs in {svc['namespace']!r}."
    if zone["environment"] != svc["environment"]:
        return "Management zone has no environment rule, so staging problems reach the production on-call."
    return None


def _owner(svc, cfg):
    if cfg["tags"].get("owner") != svc["team"]:
        return f"Entities get no owner tag for team {svc['team']!r}; a problem cannot be assigned."
    return None


def _coverage(svc, cfg):
    missing = [s for s in SEVERITIES if s not in cfg["alerting"]["delay_minutes"]]
    if missing:
        return f"Alerting profile has no rule for {', '.join(missing)}: those problems page nobody."
    return None


def _delay(svc, cfg):
    delays = cfg["alerting"]["delay_minutes"]
    late = [f"{s} waits {delays[s]} min (limit {MAX_DELAY[svc['tier']][s]})"
            for s in SEVERITIES if s in delays and delays[s] > MAX_DELAY[svc["tier"]][s]]
    return f"Tier {svc['tier']} delay exceeded: {'; '.join(late)}." if late else None


def _channel(svc, cfg):
    if cfg["alerting"]["channel"] != svc["on_call_channel"]:
        return f"Problems go to {cfg['alerting']['channel']}, the team is on call at {svc['on_call_channel']}."
    return None


def _slo(svc, cfg):
    if cfg["slo"]["target"] < required_target(svc):
        return f"SLO target {cfg['slo']['target']}% is below the required {required_target(svc)}%."
    return None


def _masking(svc, cfg):
    missing = [c for c in svc["data_classes"] if c not in cfg["masking"]]
    return f"Logs carry {', '.join(missing)} with no masking rule." if missing else None


def _access(svc, cfg):
    writers = [a["group"] for a in cfg["access"] if a["group"] == svc["viewer_group"] and a["permission"] != "read"]
    return f"Viewer group {writers[0]} is granted write on monitoring settings." if writers else None


def _fix(*path):
    def apply(svc, cfg):
        source = standard_config(svc)
        target = cfg
        for key in path[:-1]:
            source, target = source[key], target[key]
        target[path[-1]] = source[path[-1]]
    return apply


def _fix_delays(svc, cfg):
    delays = cfg["alerting"]["delay_minutes"]
    for severity, limit in MAX_DELAY[svc["tier"]].items():
        if severity in delays:
            delays[severity] = min(delays[severity], limit)


def _fix_coverage(svc, cfg):
    for severity, limit in MAX_DELAY[svc["tier"]].items():
        cfg["alerting"]["delay_minutes"].setdefault(severity, limit)


CHECKS = [
    ("zone-scope", "Management zone is scoped to this service and environment", _zone, _fix("zone")),
    ("owner-tag", "Auto-tag names the owning team", _owner, _fix("tags")),
    ("alert-coverage", "Every problem severity is routed", _coverage, _fix_coverage),
    ("alert-delay", "Paging delay is within the tier limit", _delay, _fix_delays),
    ("channel", "Notifications reach the on-call channel", _channel, _fix("alerting", "channel")),
    ("slo-target", "SLO target meets the tier floor and the team's requirement", _slo, _fix("slo")),
    ("log-masking", "Sensitive log data is masked at ingest", _masking, _fix("masking")),
    ("least-privilege", "Viewer group is read only", _access, _fix("access")),
]
FIXES = {check_id: fix for check_id, _, _, fix in CHECKS}


def apply_fixes(svc, fixes):
    cfg = copy.deepcopy(svc["draft"])
    for check_id in fixes:
        FIXES[check_id](svc, cfg)
    return cfg


def run_checks(svc, cfg):
    results = []
    for check_id, title, check, _ in CHECKS:
        finding = check(svc, cfg)
        results.append({"id": check_id, "title": title, "passed": finding is None, "finding": finding})
    return results
