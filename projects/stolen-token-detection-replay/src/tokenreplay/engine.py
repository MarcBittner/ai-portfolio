"""Runs the detections, gates tuning changes, and carries out the (simulated) revoke."""

from . import detections, telemetry

# The only tuning changes that can be proposed. The model picks an id; it cannot write code.
TUNINGS = {
    "vpn-managed": {"label": "Ignore the company VPN when the device is managed", "when": {"network": "corp-vpn", "device_managed": True}},
    "mfa-passed": {"label": "Ignore sessions that passed MFA", "when": {"mfa": True}},
    "hosting-only": {"label": "Only alert on hosting providers", "unless": {"network_type": "hosting"}},
    "mobile-managed": {"label": "Ignore mobile carriers when the device is managed", "when": {"network_type": "mobile", "device_managed": True}},
}


def allow_fn(applied):
    def allow(event):
        for key in applied:
            t = TUNINGS[key]
            if "when" in t and all(event.get(k) == v for k, v in t["when"].items()):
                return True
            if "unless" in t and any(event.get(k) != v for k, v in t["unless"].items()):
                return True
        return False

    return allow


def run_tests(applied=()):
    allow = allow_fn(applied)
    rows = []
    for d in detections.ALL:
        for name, event, want in d.TESTS:
            got = bool(d.rule(event, allow))
            rows.append({"rule": d.RULE_ID, "test": name, "want": want, "got": got, "pass": got == want})
    return rows


def replay(applied=(), offline=()):
    allow = allow_fn(applied)
    alerts = []
    for e in sorted(telemetry.EVENTS, key=lambda x: x["time"]):
        if e["log"] in offline:
            continue
        for d in detections.ALL:
            if d.rule(e, allow):
                alerts.append({"event": e["id"], "time": e["time"], "rule": d.RULE_ID, "severity": d.SEVERITY, "title": d.title(e), "user": e["user"],
                               "session": e["session"], "truth": e["truth"]})
    attacks = {e["id"] for e in telemetry.EVENTS if e["truth"] == "attack"}
    caught = {a["event"] for a in alerts if a["truth"] == "attack"}
    return {"alerts": alerts, "caught": len(caught), "attack_events": len(attacks), "missed": sorted(attacks - caught),
            "false_alerts": sum(a["truth"] == "benign" for a in alerts),
            "blind": [f"{s} logs are not arriving: {', '.join(d.RULE_ID for d in detections.ALL if s == d.LOG_TYPE)} cannot fire" for s in offline]}


def gate(change, applied=()):
    """A tuning change merges only if tests pass, no caught attack is lost and noise goes down."""
    if change not in TUNINGS:
        raise KeyError(change)
    before = replay(applied)
    after = replay((*applied, change))
    tests = run_tests((*applied, change))
    lost = sorted(set(after["missed"]) - set(before["missed"]))
    failed = [t for t in tests if not t["pass"]]
    quieter = before["false_alerts"] - after["false_alerts"]
    checks = [
        {"check": "Unit tests", "ok": not failed, "detail": f"{len(tests) - len(failed)}/{len(tests)} pass" + ("".join(f"; fails: {t['test']}" for t in failed))},
        {"check": "No true positive lost", "ok": not lost, "detail": "every attack event still alerts" if not lost else "would stop seeing " + ", ".join(lost)},
        {"check": "Noise goes down", "ok": quieter > 0, "detail": f"false alerts {before['false_alerts']} -> {after['false_alerts']}"},
    ]
    return {"change": change, "label": TUNINGS[change]["label"], "checks": checks, "merge": all(c["ok"] for c in checks), "before": before, "after": after}


def sessions(applied=()):
    """Alerts grouped by session: one incident per stolen credential."""
    out = {}
    for a in replay(applied)["alerts"]:
        out.setdefault(a["session"], {"session": a["session"], "user": a["user"], "alerts": []})["alerts"].append(a)
    return out


def evidence(session):
    return [e for e in telemetry.EVENTS if e["session"] == session]


def facts(session):
    ev = evidence(session)
    moved = [e for e in ev if e["network"] != e["signin_network"]]
    unmanaged = [e for e in moved if not e["device_managed"]]
    keys = [e["target"] for e in unmanaged if e["action"] == "iam.CreateAccessKey"]
    secrets = [e["target"] for e in unmanaged if e["action"] == "env.secret.read"]
    actions = []
    if unmanaged:
        actions = ["revoke-session"] + [f"disable-key:{k}" for k in keys] + [f"rotate-secret:{s}" for s in secrets]
    return {"verdict": "stolen token" if unmanaged else "benign network change", "cite": [e["id"] for e in (unmanaged or moved or ev)], "actions": actions,
            "keys": keys, "secrets": secrets}
