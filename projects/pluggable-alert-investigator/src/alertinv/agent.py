"""The investigation. A model orders the questions; code runs them, weighs the evidence and decides."""

import re
from dataclasses import asdict, dataclass

from alertinv import gateway
from alertinv.schema import Event
from alertinv.store import Store

HOUR = 3600
# The gateway caches identical prompts, so a slow first answer is there for the next run.
PLAN_WAIT_S = 8


@dataclass(frozen=True)
class Alert:
    id: str
    title: str
    user: str
    ip: str
    ts: int


ALERTS = {a.id: a for a in [
    Alert("ALR-1", "dana signed in from a new country", "dana", "203.0.113.50", 1772615191),
    Alert("ALR-2", "sam signed in from a new country", "sam", "198.51.100.7", 1772619303),
    Alert("ALR-3", "lee signed in from a new country", "lee", "198.51.100.7", 1772624413),
]}

# question id -> (source that can answer it, the question)
QUESTIONS = {
    "signin": ("identity", "How did the sign-in and MFA go?"),
    "laptop": ("endpoint", "What ran on the person's laptop around then?"),
    "cloud": ("cloud", "What did that address do in the cloud account?"),
    "data": ("files", "Did data leave through file downloads?"),
}


def _finding(weight: str, claim: str, events: list[Event]) -> dict:
    return {"weight": weight, "claim": claim, "evidence": [e.id for e in events]}


def ask_signin(alert: Alert, events: list[Event]) -> list[dict]:
    out = []
    denied = [e for e in events if e.action == "mfa_push" and e.outcome == "denied" and e.ip == alert.ip]
    accepted = [e for e in events if e.action == "mfa_push" and e.outcome == "success" and e.ip == alert.ip]
    if len(denied) >= 3 and accepted:
        out.append(_finding("bad", f"{len(denied)} MFA prompts were denied before one was accepted from {alert.ip}", denied + accepted[:1]))
    elif accepted:
        out.append(_finding("info", f"MFA was accepted on the first prompt from {alert.ip}", accepted[:1]))
    return out


def ask_laptop(alert: Alert, events: list[Event]) -> list[dict]:
    vpn = [e for e in events if e.target == "corp-vpn.exe" and 0 <= alert.ts - e.ts <= HOUR]
    if vpn:
        return [_finding("good", f"The company VPN client started on {vpn[0].host} shortly before the sign-in", vpn[:1])]
    if events:
        return [_finding("info", f"{events[0].host} shows ordinary programs and no VPN client before the sign-in", events[-1:])]
    return []


def ask_cloud(alert: Alert, events: list[Event]) -> list[dict]:
    mine = [e for e in events if e.ip == alert.ip and e.ts >= alert.ts]
    risky = [e for e in mine if e.target.startswith(("CreateAccessKey", "AttachUserPolicy"))]
    if risky:
        return [_finding("bad", f"The new session created a long-lived key or granted itself rights: {', '.join(e.target for e in risky)}", risky)]
    if mine:
        return [_finding("good", f"The session only read from the cloud account ({', '.join(e.target for e in mine)})", mine)]
    return []


def ask_data(alert: Alert, events: list[Event]) -> list[dict]:
    mine = [e for e in events if e.ip == alert.ip and e.ts >= alert.ts]
    total = sum(int(e.target) for e in mine)
    if total >= 100:
        return [_finding("bad", f"{total} files were downloaded from {alert.ip} after the sign-in", mine)]
    if mine:
        return [_finding("good", f"Only {total} file(s) were downloaded from that address", mine)]
    return []


ASK = {"signin": ask_signin, "laptop": ask_laptop, "cloud": ask_cloud, "data": ask_data}


def plan(alert: Alert, available: list[str], visitor: str = "") -> tuple[list[str], str]:
    """The model may only reorder known question ids. Anything it leaves out still runs."""
    default = [q for q in QUESTIONS if q in available]
    if len(default) < 2:
        return default, "code (only one question can be answered)"
    menu = "\n".join(f"{q}: {QUESTIONS[q][1]}" for q in default)
    out = gateway.chat("You plan a security investigation. Reply with the keywords only, most useful first, separated by commas. "
                       "Example: laptop, signin", f"Alert: {alert.title}.\nKeywords:\n{menu}", 16, visitor, timeout=PLAN_WAIT_S)
    if out is None or out.get("tier") == "error":
        return default, "code (no model answered)"
    picked = list(dict.fromkeys(w for w in re.findall(r"[a-z]+", out["text"].lower()) if w in default))
    if not picked:
        return default, "code (the model's reply named no known question)"
    return picked + [q for q in default if q not in picked], f"model, tier {out['tier']}"


def decide(findings: list[dict], gaps: list[dict], trusted: str) -> tuple[str, str]:
    bad = sum(f["weight"] == "bad" for f in findings)
    if bad >= 2:
        return "malicious", "Two or more independent signs of takeover."
    if bad:
        return "needs analyst", "One strong sign. Not enough to act on alone."
    if trusted and not gaps:
        return "benign", "No sign of takeover, every question was answered, and an analyst has vouched for the address."
    if trusted:
        return "needs analyst", "An analyst vouched for the address, but some questions cannot be answered yet."
    return "needs analyst", "Nothing harmful found, but nobody has told the system what this address is."


def investigate(alert: Alert, store: Store, connected: set[str], notes: dict[str, str], visitor: str = "", use_model: bool = True) -> dict:
    available = [q for q, (source, _) in QUESTIONS.items() if source in connected]
    order, planned_by = plan(alert, available, visitor) if use_model else (available, "code")
    findings, timeline, steps = [], {}, []
    for q in order:
        source, text = QUESTIONS[q]
        events = store.around(alert.user, alert.ts - 2 * HOUR, alert.ts + HOUR, source)
        found = ASK[q](alert, events)
        findings += found
        timeline.update({e.id: asdict(e) for e in events})
        steps.append({"question": text, "source": source, "events": len(events), "findings": len(found)})
    gaps = [{"source": source, "question": text} for source, text in QUESTIONS.values() if source not in connected]
    trusted = notes.get(alert.ip, "")
    if trusted:
        findings.append({"weight": "good", "claim": f"Analyst note: {alert.ip} is {trusted}", "evidence": []})
    verdict, why = decide(findings, gaps, trusted)
    action = {"malicious": f"End {alert.user}'s sessions, disable any new keys, and reset MFA.",
              "benign": "Close the alert and record why.",
              "needs analyst": "Hand to an analyst with the evidence below and the open questions."}[verdict]
    return {"alert": asdict(alert), "verdict": verdict, "why": why, "action": action, "planned_by": planned_by, "steps": steps,
            "findings": findings, "gaps": gaps, "timeline": sorted(timeline.values(), key=lambda e: e["ts"])}
