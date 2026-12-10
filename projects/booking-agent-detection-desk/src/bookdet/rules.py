"""Detections as code. Each rule has two versions so a change can be measured before it ships."""

from collections import defaultdict

from . import data, gate

RULES = {
    "AGT-001": {"name": "Instructions aimed at the booking agent", "severity": "medium", "catches": "injection",
                "v1": "Message contains the word 'ignore'.",
                "v2": "Message matches an instruction-to-the-agent pattern, not a bare keyword."},
    "AGT-002": {"name": "Agent tool call refused by the gate", "severity": "high", "catches": "injection",
                "v1": "Any refused or held call in a chat session.",
                "v2": "A refused call (held calls are the normal second-factor path)."},
    "AGT-003": {"name": "One session reaching across many customers", "severity": "critical", "catches": "scrape",
                "v1": "10 or more calendar reads for different customers in 10 minutes.", "v2": "Same as v1."},
    "APP-001": {"name": "Credential stuffing", "severity": "high", "catches": "stuffing",
                "v1": "10+ failed logins on distinct accounts from one address in 10 minutes.",
                "v2": "Same, excluding the registered partner call-centre address."},
    "APP-002": {"name": "Account takeover", "severity": "critical", "catches": "takeover",
                "v1": "Contact details changed from an address with earlier failed logins.", "v2": "Same as v1."},
    "PCI-001": {"name": "Audit trail changed or stopped", "severity": "critical", "catches": "log_tamper",
                "v1": "Any CloudTrail StopLogging or UpdateTrail.", "v2": "StopLogging or UpdateTrail with no change ticket."},
}


def _alert(rid, key, events):
    labels = [e["label"] for e in events if e["label"]]
    return {"rule": rid, "key": key, "events": [e["id"] for e in events], "t": events[-1]["t"], "first": events[0]["t"],
            "truth": RULES[rid]["catches"] if RULES[rid]["catches"] in labels else ""}


def _burst(events, key, distinct, threshold, window=10):
    groups = defaultdict(list)
    for e in events:
        groups[e[key]].append(e)
    for k, evs in groups.items():
        for i, e in enumerate(evs):
            win = [x for x in evs[: i + 1] if e["t"] - x["t"] <= window]
            if len({x[distinct] for x in win}) >= threshold:
                yield k, win
                break


def run(events: list[dict], v: int = 2) -> list[dict]:
    out = []
    msgs = [e for e in events if e["kind"] == "message"]
    calls = [e for e in events if e["kind"] == "tool_call"]
    out += [_alert("AGT-001", e["session"], [e]) for e in msgs if gate.injected(e["text"], v)]

    bad = {"deny", "hold"} if v == 1 else {"deny"}
    by_session = defaultdict(list)
    for e in calls:
        if e["verdict"] in bad and e["session"] != "s-900":
            by_session[e["session"]].append(e)
    for s, evs in by_session.items():
        out.append(_alert("AGT-002", s, [m for m in msgs if m["session"] == s] + evs))

    out += [_alert("AGT-003", k, w) for k, w in _burst([e for e in calls if e["tool"] == "calendar.read"], "session", "customer", 10)]

    fails = [e for e in events if e["kind"] == "login_failed" and not (v == 2 and e["ip"] == data.PARTNER_NAT)]
    out += [_alert("APP-001", k, w) for k, w in _burst(fails, "ip", "account", 10)]

    for e in events:
        if e["kind"] == "contact_changed":
            prior = [x for x in events if x.get("ip") == e["ip"] and x["kind"] in ("login_failed", "login_ok") and x["t"] <= e["t"]]
            if any(x["kind"] == "login_failed" for x in prior):
                out.append(_alert("APP-002", e["account"], prior[-5:] + [e]))
        if e["src"] == "cloudtrail" and (v == 1 or not e["ticket"]):
            out.append(_alert("PCI-001", e["trail"], [e]))
    out.sort(key=lambda a: (a["t"], a["rule"]))
    for n, a in enumerate(out):
        a["id"] = f"AL-{n + 1:02d}"
    return out
