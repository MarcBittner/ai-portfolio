"""Sign-in decision: every check is evaluated, the worst result wins."""

from . import data

ORDER = {"pass": 0, "step_up": 1, "deny": 2}
TIER_RANK = {"standard": 0, "internal": 1, "privileged": 2}


def _version(text):
    return tuple(int(p) for p in text.split("."))


# key, signal source, label, lowest tier it applies to, outcome when it fails, ok(signin, device), fix, owner
CHECKS = [
    ("group", "Identity (Okta)", "User is in a group assigned to the app", 0, "deny",
     lambda s, d: bool(set(s["groups"]) & set(data.APP_GROUPS[s["app"]])), "Request access through the app owner", "App owner"),
    ("factor", "Identity (Okta)", "Phishing-resistant sign-in (Okta FastPass)", 2, "step_up",
     lambda s, d: s["factor"] == "fastpass", "Enroll Okta FastPass and stop using SMS or push", "Identity team"),
    ("registered", "Device trust", "Device is registered to the user", 0, "deny",
     lambda s, d: d["registered"], "Register the device in Okta Verify, or use a company laptop", "IT help desk"),
    ("managed", "Device trust", "Device is managed by the company", 1, "deny",
     lambda s, d: d["managed"], "Enroll the device in device management", "IT help desk"),
    ("encrypted", "Device trust", "Disk is encrypted", 1, "deny",
     lambda s, d: d["encrypted"], "Turn on FileVault or BitLocker", "Endpoint team"),
    ("os", "Device trust", "Operating system is at or above the minimum", 1, "step_up",
     lambda s, d: _version(d["version"]) >= _version(data.MIN_OS[d["os"]]), "Install the pending OS upgrade", "Endpoint team"),
    ("sensor", "Endpoint (CrowdStrike)", "Falcon sensor is running at full function", 1, "deny",
     lambda s, d: d["sensor"] == "running", "Repair or reinstall the sensor so it leaves reduced functionality", "Endpoint team"),
    ("prevention", "Endpoint (CrowdStrike)", "Prevention policy is assigned", 2, "deny",
     lambda s, d: d["policy"] == "prevent", "Add the host to the prevention policy group", "Endpoint team"),
    ("detection", "Endpoint (CrowdStrike)", "No open high-severity detection, host not contained", 1, "deny",
     lambda s, d: not d["open_detection"] and not d["contained"], "Triage and close the detection", "Security operations"),
]


def decide(signin_id, fixed=()):
    signin = next((s for s in data.SIGNINS if s["id"] == signin_id), None)
    if signin is None:
        raise KeyError(signin_id)
    device = data.DEVICES[signin["host"]]
    tier = data.APPS[signin["app"]]["tier"]
    steps, result = [], "pass"
    for key, source, label, lowest, outcome, ok, fix, owner in CHECKS:
        if TIER_RANK[tier] < lowest:
            status = "not_required"
        elif key in fixed:
            status = "fixed"
        elif ok(signin, device):
            status = "pass"
        else:
            status = outcome
            result = max(result, outcome, key=ORDER.get)
        steps.append({"key": key, "source": source, "label": label, "status": status, "fix": fix, "owner": owner})
    decision = {"pass": "ALLOW", "step_up": "STEP UP", "deny": "DENY"}[result]
    failed = [s for s in steps if s["status"] in ("deny", "step_up")]
    reason = "; ".join(s["label"] + ": no" for s in failed) or "Every required check passed"
    return {
        "signin": signin, "app": data.APPS[signin["app"]], "device": device, "steps": steps,
        "decision": decision, "reason": reason,
        "audit": {"time": signin["time"], "actor": signin["user"], "target": data.APPS[signin["app"]]["name"],
                  "device": signin["host"], "outcome": decision, "failed_checks": [s["key"] for s in failed],
                  "simulated_fixes": sorted(fixed)},
    }


def overview():
    return [{**{k: r["signin"][k] for k in ("id", "user", "role", "host", "time")},
             "app": r["app"]["name"], "tier": r["app"]["tier"], "decision": r["decision"]}
            for r in (decide(s["id"]) for s in data.SIGNINS)]
