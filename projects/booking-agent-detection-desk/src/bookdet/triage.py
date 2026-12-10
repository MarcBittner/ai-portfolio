"""Triage without a human where it is safe: enrich, correlate, contain, capture evidence. The model only words it, and its answer is checked."""

import hashlib
import json
import re

from . import model, rules

AUTO = {"AGT-001": "Quarantine the message", "AGT-002": "End the agent session and quarantine the message", "AGT-003": "End the agent session",
        "APP-001": "Rate-limit the source address"}
HUMAN = {"APP-002": "Lock the account and call the owner", "PCI-001": "Restart logging and review the role"}
VERDICTS = {"true_positive", "benign", "needs_human"}
SYSTEM = ('You triage one security alert. Reply with JSON only: {"verdict": "true_positive" | "benign" | "needs_human", '
          '"cites": [event ids you used], "summary": "one or two plain sentences"}. Cite only ids you were given.')


def facts(alert: dict, events: dict) -> list[str]:
    evs = [events[i] for i in alert["events"]]
    out = [f"{len(evs)} event(s) over {alert['t'] - alert['first']} minute(s)"]
    denied = [e for e in evs if e.get("verdict") == "deny"]
    if denied:
        out.append(f"{len(denied)} tool call(s) refused before running: {', '.join(sorted({e['tool'] for e in denied}))}")
    if any(e.get("author") == "pro" for e in evs):
        out.append("The text was written by the pro, not the account owner")
    if any(e["kind"] == "login_failed" for e in evs):
        out.append(f"{len({e['account'] for e in evs if e['kind'] == 'login_failed'})} account(s) with failed logins from {evs[0]['ip']}")
    if alert["rule"] == "PCI-001":
        out.append(f"{evs[0]['kind']} by {evs[0]['actor']}, change ticket: {evs[0]['ticket'] or 'none'}")
    return out


def triage(alert: dict, events: dict) -> dict:
    r = alert["rule"]
    human = r in HUMAN
    return {"facts": facts(alert, events), "severity": rules.RULES[r]["severity"], "action": HUMAN[r] if human else AUTO[r],
            "route": "page on-call" if human else "resolved automatically"}


def chain(alerts: list[dict], events: dict) -> list[dict]:
    """Hash-chained evidence record: editing any earlier entry breaks every later hash."""
    prev, out = "0" * 16, []
    for a in alerts:
        body = {"alert": a["id"], "rule": a["rule"], "events": [events[i] for i in a["events"]], "prev": prev}
        prev = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        out.append({"alert": a["id"], "rule": a["rule"], "hash": prev, "body": body})
    return out


def verify_chain(entries: list[dict]) -> bool:
    prev = "0" * 16
    for e in entries:
        if e["body"]["prev"] != prev or hashlib.sha256(json.dumps(e["body"], sort_keys=True).encode()).hexdigest()[:16] != e["hash"]:
            return False
        prev = e["hash"]
    return True


def model_input(alert: dict, events: dict) -> str:
    evs = []
    for i in alert["events"][:12]:
        e = {k: v for k, v in events[i].items() if k not in ("label", "text", "to")}
        if "text" in events[i]:
            e["text"] = "[withheld: untrusted message text]"
        evs.append(e)
    return json.dumps({"rule": rules.RULES[alert["rule"]]["name"], "facts": facts(alert, events), "events": evs})


def check(raw: str, alert: dict, events: dict) -> tuple[dict | None, str]:
    """The verification layer: the model's triage is used only if every test passes."""
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except ValueError:
        d = None
    if not isinstance(d, dict):
        return None, "the reply was not JSON"
    if d.get("verdict") not in VERDICTS:
        return None, "unknown verdict"
    cites = d.get("cites")
    if not isinstance(cites, list) or not cites or not all(isinstance(c, str) and c in alert["events"] for c in cites):
        return None, "it cited no event, or an event that is not part of this alert"
    refused = any(events[i].get("verdict") == "deny" for i in alert["events"])
    if d["verdict"] == "benign" and (refused or rules.RULES[alert["rule"]]["severity"] == "critical"):
        return None, "it tried to close an alert with a refused tool call or critical severity as benign"
    if not isinstance(d.get("summary"), str) or not d["summary"].strip():
        return None, "no summary"
    return d, ""


def explain(alert: dict, events: dict, visitor: str = "", raw: str | None = None) -> dict:
    sent = model_input(alert, events)
    template = {"verdict": "needs_human" if alert["rule"] in HUMAN else "true_positive", "cites": alert["events"][:3],
                "summary": f"{rules.RULES[alert['rule']]['name']}: " + "; ".join(facts(alert, events)) + "."}
    reply = {"text": raw, "tier": "supplied"} if raw is not None else model.chat(SYSTEM, sent, 160, visitor)
    if reply is None or reply.get("tier") == "error":
        return {"used": "template", "why": (reply or {}).get("error", "no model configured"), "tier": "none", "result": template, "sent": sent, "raw": ""}
    ok, why = check(reply["text"], alert, events)
    return {"used": "model" if ok else "template", "why": why, "tier": reply["tier"], "model": reply.get("model", ""), "result": ok or template,
            "sent": sent, "raw": reply["text"]}
