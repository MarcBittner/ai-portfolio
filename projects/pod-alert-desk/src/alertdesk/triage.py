"""Ordered rules over an alert's pods, events, logs and release. They name a cause or say they cannot."""

import re

FRESH_MINUTES = 60
ACTIONS = {
    "rollback": "Roll back the release",
    "restart": "Restart the pods",
    "scale": "Add replicas",
    "memory": "Raise the memory limit",
    "escalate": "Escalate to the database owner",
    "tune": "Change the monitor, not the service",
}
# SEV: (acknowledge within, escalate if not fixed within), minutes. A made-up table.
SLA = {"SEV1": (5, 15), "SEV2": (15, 45), "SEV3": (60, 480)}

SECRETS = [
    (re.compile(r"\b(?:\d[ -]?){12,18}\d\b"), "[card number]"),
    (re.compile(r"\bMBR-\d{4,}\b", re.I), "[member id]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[social security number]"),
]


def redact(text):
    for pattern, label in SECRETS:
        text = pattern.sub(label, text)
    return text


def cause(alert):
    pods, log = alert["pods"], "\n".join(alert["logs"])
    events = "\n".join(alert["events"])
    fresh = alert["release"]["minutes_ago"] <= FRESH_MINUTES
    broken = [p for p in pods if not p["ready"]]
    if any(p["status"] in ("ImagePullBackOff", "ErrImagePull") for p in pods):
        return "image", [e for e in alert["events"] if "pull" in e.lower()]
    if any(p["last_reason"] == "OOMKilled" for p in pods):
        return "memory", [f"{p['name']}: last state OOMKilled, {p['restarts']} restarts" for p in pods if p["last_reason"] == "OOMKilled"] + [e for e in alert["events"] if "memory" in e]
    if re.search(r"Too many connections|connection pool exhausted", log, re.I):
        return "database", [line for line in alert["logs"] if "connections" in line]
    if broken and fresh and "Back-off restarting" in events:
        return "release", [f"release {alert['release']['version']} went out {alert['release']['minutes_ago']} minutes before"] + [line for line in alert["logs"] if "ERROR" in line or "FATAL" in line]
    readings, limit = alert["monitor"]["readings"], alert["monitor"]["threshold"]
    if not broken and "ERROR" not in log and readings[-1] <= limit:
        return "noise", [f"back to {readings[-1]} with a threshold of {limit}", "every pod is ready and the log shows no error"]
    return "unknown", []


CAUSES = {
    "release": ("The new release cannot start", "The new pods exit on start and the old ones carry the load alone.", "rollback"),
    "memory": ("Pods are killed for using more memory than their limit", "Nothing was released lately. The limit is too low for what the service now does, or it leaks.", "memory"),
    "database": ("The database has no free connections", "The pods are healthy. They wait for a connection that never comes.", "escalate"),
    "image": ("The new image cannot be pulled", "The rollout is stuck. The old pods still serve.", "rollback"),
    "noise": ("No fault: the monitor fired on expected work", "A short rise that ended by itself.", "tune"),
    "unknown": ("Cannot tell from what is here", "No rule matches. Escalate and keep looking.", "escalate"),
}


def severity(alert, kind):
    if kind == "noise":
        return "SEV3"
    peak = max(alert["monitor"]["readings"])
    if alert["money"]:
        return "SEV1" if peak >= 5 else "SEV2"
    ready = sum(p["ready"] for p in alert["pods"])
    return "SEV2" if ready * 2 < len(alert["pods"]) or kind == "memory" else "SEV3"


def diagnose(alert):
    kind, evidence = cause(alert)
    title, means, best = CAUSES[kind]
    sev = severity(alert, kind)
    ack, up = SLA[sev]
    return {"cause": kind, "title": title, "means": means, "evidence": [redact(e) for e in evidence], "severity": sev, "acknowledge_in": ack, "escalate_after": up, "suggested": best}


# (cause, action): (result, what you see)
OUTCOMES = {
    ("release", "rollback"): ("fixed", "The previous release is back on every pod and the error rate falls under the threshold."),
    ("release", "restart"): ("no", "The pods start, hit the same missing setting and exit again. The restart count goes up."),
    ("release", "scale"): ("no", "The extra pods run the same release and crash the same way."),
    ("release", "memory"): ("no", "Memory was not the problem. The pods still exit on start."),
    ("memory", "memory"): ("fixed", "The pods stay up with room to spare. Still open: find what made memory grow."),
    ("memory", "restart"): ("held", "Quiet for a few minutes, then the pods are killed again."),
    ("memory", "scale"): ("held", "Fewer requests per pod, but each large job still needs more than the limit."),
    ("memory", "rollback"): ("no", "The last release was days ago. Going back does not change memory use."),
    ("database", "escalate"): ("fixed", "The database owner ends a reporting query that held the connections. Lookups succeed again."),
    ("database", "scale"): ("harm", "Each new pod asks for more connections. Timeouts get worse."),
    ("database", "restart"): ("held", "Connections free for a moment, then fill again."),
    ("database", "rollback"): ("no", "The release is a day old and the pods are healthy. Nothing changes."),
    ("image", "rollback"): ("fixed", "The stuck pod is removed and the deployment is whole again. Still open: publish the image."),
    ("image", "restart"): ("harm", "The old pods that still worked are restarted and service drops for a moment. The new image is still missing."),
    ("image", "scale"): ("no", "New pods ask for the same missing image."),
    ("image", "memory"): ("no", "The pod never started, so its memory limit does not matter."),
    ("noise", "tune"): ("fixed", "Nothing on the service changes. Set the new rule with the replay below."),
    ("noise", "restart"): ("harm", "A restart would cut the running report."),
    ("noise", "rollback"): ("harm", "Going back a release for a normal job risks a real fault."),
    ("noise", "escalate"): ("no", "Someone is woken for work that had already finished."),
}


def act(alert, action):
    d = diagnose(alert)
    result, text = OUTCOMES.get((d["cause"], action), ("no", "This does not touch the cause."))
    label = {"fixed": "Fixed", "held": "Holds only for a while", "no": "Does not help", "harm": "Makes it worse"}[result]
    return {"action": ACTIONS[action], "result": result, "label": label, "text": text}
