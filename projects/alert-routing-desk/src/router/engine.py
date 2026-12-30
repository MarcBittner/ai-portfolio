"""Group alerts over the dependency graph, score each suspect from cited evidence, and decide whether to route or ask."""

import hashlib
import json

from router.bm25 import BM25
from router.world import CHANGES, PAST, RUNBOOKS, SERVICES, TEAMS

_books = BM25([f"{title} {words}" for _, title, words, _ in RUNBOOKS.values()])
_past = BM25([text for _, _, text in PAST])
DEFAULT_THRESHOLD = 0.6


class BadInput(ValueError):
    pass


def parse(text: str) -> list[dict]:
    alerts = []
    for n, line in enumerate((ln.strip() for ln in text.splitlines()), 1):
        if not line:
            continue
        service, sep, message = line.partition(":")
        service = service.strip().lower()
        if not sep or not message.strip():
            raise BadInput(f"line {n}: write it as 'service: what is wrong'")
        if service not in SERVICES:
            raise BadInput(f"line {n}: unknown service '{service[:40]}'. Known: {', '.join(SERVICES)}")
        alerts.append({"id": f"A{len(alerts) + 1}", "service": service, "message": message.strip()})
    if not alerts:
        raise BadInput("alerts: add at least one line")
    if len(alerts) > 40:
        raise BadInput("alerts: at most 40 lines")
    return alerts


def reaches(start: str) -> set[str]:
    seen, todo = set(), [start]
    while todo:
        for dep in SERVICES[todo.pop()][1]:
            if dep not in seen:
                seen.add(dep)
                todo.append(dep)
    return seen


def group(alerts: list[dict]) -> list[list[dict]]:
    """Alerts belong together when one alerting service depends on the other, or both call the same alerting one."""
    groups: list[tuple[set[str], list[dict]]] = []
    for a in alerts:
        names, members = {a["service"]}, [a]
        keep = []
        for g_names, g_alerts in groups:
            linked = any(x == y or x in reaches(y) or y in reaches(x) for x in names for y in g_names)
            if linked:
                names |= g_names
                members += g_alerts
            else:
                keep.append((g_names, g_alerts))
        groups = [*keep, (names, members)]
    return [sorted(m, key=lambda a: int(a["id"][1:])) for _, m in groups]


def rank(alerts: list[dict]) -> list[dict]:
    alerting = {a["service"] for a in alerts}
    text = " ".join(a["message"] for a in alerts)
    suspects = alerting | {d for s in alerting for d in SERVICES[s][1]}
    out = []
    for s in sorted(suspects):
        evidence = []
        own = [a for a in alerts if a["service"] == s]
        below = alerting & reaches(s)
        above = [a for a in alerting if s in reaches(a)]
        if own:
            evidence.append((2.0, f"{s} is alerting itself", [a["id"] for a in own]))
        if above:
            evidence.append((1.0 + 0.8 * len(above), f"{len(above)} alerting service(s) depend on {s}", [a["id"] for a in alerts if a["service"] in above]))
        if below:
            evidence.append((-2.5 * len(below), f"something {s} depends on is alerting too", [a["id"] for a in alerts if a["service"] in below]))
        for i, (rid, (svc, title, _, _)) in enumerate(RUNBOOKS.items()):
            score = _books.score(" ".join(a["message"] for a in own) or text, i)
            if svc == s and score > 0:
                evidence.append((min(score, 6.0) * (0.5 if own else 0.25), f"runbook '{title}' matches the wording", [rid]))
        hits = sorted(((_past.score(text, i), pid) for i, (pid, svc, _) in enumerate(PAST) if svc == s), reverse=True)
        if hits and hits[0][0] > 1.5:
            evidence.append((min(hits[0][0], 8.0) * 0.25, "a past incident here read like this one", [hits[0][1]]))
        for cid, svc, minutes, what in CHANGES:
            if svc == s and minutes <= 30 and own and any(w in text.lower() for w in ("deploy", "release", "exception")):
                evidence.append((2.0, f"{what} went out {minutes} minutes before", [cid]))
        score = sum(w for w, _, _ in evidence)
        out.append({"service": s, "team": TEAMS[SERVICES[s][0]], "score": round(score, 2), "alerting": bool(own),
                    "evidence": [{"points": round(w, 2), "says": says, "cites": cites} for w, says, cites in evidence]})
    return sorted(out, key=lambda c: (-c["score"], c["service"]))


def confidence(ranked: list[dict]) -> float:
    """Lead of the first team over the next team, and whether the suspect itself raised an alert."""
    top = ranked[0]
    other = max((c["score"] for c in ranked[1:] if c["team"] != top["team"]), default=0.0)
    if top["score"] <= 0:
        return 0.0
    lead = (top["score"] - max(other, 0.0)) / top["score"]
    strength = min(top["score"] / 7.0, 1.0)
    return round(max(0.0, min(0.99, (0.4 + lead) * strength)) * (1.0 if top["alerting"] else 0.6), 2)


def incident(alerts: list[dict], threshold: float) -> dict:
    ranked = rank(alerts)
    top = ranked[0]
    conf = confidence(ranked)
    book = next(((rid, b) for rid, b in RUNBOOKS.items() if b[0] == top["service"]), None)
    auto = conf >= threshold
    out = {
        "alerts": alerts, "suspect": top["service"], "team": top["team"], "confidence": conf,
        "decision": "route" if auto else "ask",
        "first_alert_team": TEAMS[SERVICES[alerts[0]["service"]][0]],
        "suspects": ranked[:3],
        "fix": {"runbook": book[0], "title": book[1][1], "step": book[1][3]} if book and auto else None,
    }
    cited = sorted({c for e in top["evidence"] if e["points"] > 0 for c in e["cites"]})
    if auto:
        out["message"] = (f"{out['team']} on-call: {len(alerts)} alert(s) grouped into one incident. Likely source: {top['service']} "
                          f"(confidence {conf:.0%}). Evidence: {', '.join(cited)}.")
    else:
        choices = list(dict.fromkeys(c["team"] for c in ranked[:3]))
        out["message"] = f"I am not sure who owns this (confidence {conf:.0%}). Could be: {', '.join(choices)}. Someone on triage, please pick."
    out["fingerprint"] = hashlib.sha256(json.dumps([alerts, out["suspect"]], sort_keys=True).encode()).hexdigest()[:12]
    return out


def route(text: str, threshold: float = DEFAULT_THRESHOLD) -> list[dict]:
    return [incident(g, threshold) for g in group(parse(text))]


def run_fix(text: str, fingerprint: str, approved_by: str, threshold: float = DEFAULT_THRESHOLD) -> dict:
    """The only way a fix runs: a named person approves the exact incident they were shown."""
    who = approved_by.strip()
    if not who:
        raise BadInput("approved_by: a named person must approve")
    for inc in route(text, threshold):
        if inc["fingerprint"] == fingerprint:
            if not inc["fix"]:
                raise BadInput("fingerprint: this incident waits for a person to pick the team, so no step may run")
            return {"ran": inc["fix"]["step"], "runbook": inc["fix"]["runbook"], "service": inc["suspect"], "approved_by": who, "simulated": True}
    raise BadInput("fingerprint: the alerts changed since you looked. Route them again, then approve")
