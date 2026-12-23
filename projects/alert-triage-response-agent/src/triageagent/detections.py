"""Detections as code: each rule is a function with its own must-fire and must-stay-quiet tests."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass

from .world import EVENTS, PEOPLE, Event


@dataclass(frozen=True)
class Case:
    name: str
    events: list[Event]
    fires: bool


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    match: Callable[[list[Event], int], list[list[Event]]]
    threshold: int
    unit: str
    cases: Callable[[], list[Case]]

    def source(self) -> str:
        return inspect.getsource(self.match)


def mfa_fatigue(events, threshold):
    hits = []
    for ok in (e for e in events if e.action == "mfa.push.approved"):
        denied = [e for e in events if e.action == "mfa.push.denied" and e.actor == ok.actor and e.ip == ok.ip]
        if len(denied) >= threshold:
            hits.append([*denied, ok])
    return hits


def encoded_shell(events, threshold):
    return [[e] for e in events if e.action == "process.encoded_shell"]


def bulk_object_read(events, threshold):
    by_actor: dict[str, list] = {}
    for e in events:
        if e.action == "s3.GetObject" and e.target.startswith("member-"):
            by_actor.setdefault(e.actor, []).append(e)
    return [es for es in by_actor.values() if sum(e.detail.get("objects", 1) for e in es) >= threshold]


def risky_oauth_grant(events, threshold):
    return [[e] for e in events if e.action == "oauth.grant" and e.detail.get("publisher") == "unverified" and "offline_access" in e.detail.get("scopes", "")]


def database_open_to_internet(events, threshold):
    return [[e] for e in events if e.action == "ec2.AuthorizeSecurityGroupIngress" and e.detail.get("cidr") == "0.0.0.0/0"]


def login_failure_burst(events, threshold):
    by_ip: dict[str, list] = {}
    for e in events:
        if e.action == "login.failure":
            by_ip.setdefault(e.ip, []).append(e)
    return [es for es in by_ip.values() if len({e.actor for e in es}) >= threshold]


def service_account_new_network(events, threshold):
    hits: dict[str, list] = {}
    for e in events:
        usual = PEOPLE.get(e.actor, {}).get("usual", [])
        if e.actor.startswith("svc-") and e.ip not in usual:
            hits.setdefault(e.actor, []).append(e)
    return [es for es in hits.values() if sum(e.detail.get("rows", 0) for e in es) >= threshold]


def _ev(action: str, actor: str = "u", ip: str = "203.0.113.9", target: str = "t", **detail) -> Event:
    return Event("t", "t", "test", actor, action, target, ip, detail)


RULES: dict[str, Rule] = {r.id: r for r in [
    Rule("mfa_fatigue", "Repeated sign-in prompts, then one approved", "high", mfa_fatigue, 3, "denied prompts", lambda: [
        Case("four denied, then approved", [_ev("mfa.push.denied")] * 4 + [_ev("mfa.push.approved")], True),
        Case("one mis-tap, then approved", [_ev("mfa.push.denied"), _ev("mfa.push.approved")], False),
    ]),
    Rule("encoded_shell", "Hidden command run on a laptop", "medium", encoded_shell, 1, "events", lambda: [
        Case("encoded shell", [_ev("process.encoded_shell")], True), Case("ordinary login", [_ev("login.success")], False),
    ]),
    Rule("bulk_object_read", "Large read of member data", "high", bulk_object_read, 1000, "objects", lambda: [
        Case("5,000 objects", [_ev("s3.GetObject", target="member-x", objects=5000)], True),
        Case("20 objects", [_ev("s3.GetObject", target="member-x", objects=20)], False),
    ]),
    Rule("risky_oauth_grant", "Unverified app given lasting access to mail and files", "high", risky_oauth_grant, 1, "events", lambda: [
        Case("unverified, offline access", [_ev("oauth.grant", publisher="unverified", scopes="mail.read offline_access")], True),
        Case("verified calendar app", [_ev("oauth.grant", publisher="verified", scopes="calendar.read")], False),
    ]),
    Rule("database_open_to_internet", "Member database opened to the internet", "critical", database_open_to_internet, 1, "events", lambda: [
        Case("open to everyone", [_ev("ec2.AuthorizeSecurityGroupIngress", cidr="0.0.0.0/0")], True),
        Case("open to the VPN only", [_ev("ec2.AuthorizeSecurityGroupIngress", cidr="198.51.100.20/32")], False),
    ]),
    Rule("login_failure_burst", "Many accounts failing to sign in from one address", "medium", login_failure_burst, 5, "accounts", lambda: [
        Case("password spray on 8 accounts", [_ev("login.failure", actor=f"a{i}") for i in range(8)], True),
        Case("one person, wrong password 8 times", [_ev("login.failure")] * 8, False),
    ]),
    Rule("service_account_new_network", "Service account exporting from a new network", "high", service_account_new_network, 5000, "rows", lambda: [
        Case("12,000 rows from an unknown address", [_ev("warehouse.export", actor="svc-partner-sync", rows=12000)], True),
        Case("same export from its usual address", [_ev("warehouse.export", actor="svc-partner-sync", ip="10.20.0.9", rows=12000)], False),
    ]),
]}

SHIPPED = [r for r in RULES if r != "service_account_new_network"]

ATTACK_EVENTS = {"mfa_fatigue": "id-20", "risky_oauth_grant": "sa-01", "database_open_to_internet": "cl-20", "service_account_new_network": "sa-10"}


def run_cases(rule: Rule, threshold: int) -> list[dict]:
    return [{"name": c.name, "expect": "fires" if c.fires else "quiet", "passed": bool(rule.match(c.events, threshold)) == c.fires} for c in rule.cases()]


def evaluate(rule_id: str, threshold: int | None = None) -> dict:
    rule = RULES[rule_id]
    t = rule.threshold if threshold is None else threshold
    cases = run_cases(rule, t)
    hits = rule.match(EVENTS, t)
    known = ATTACK_EVENTS.get(rule_id)
    missed = bool(known) and not any(e.id == known for hit in hits for e in hit)
    return {"id": rule.id, "title": rule.title, "severity": rule.severity, "threshold": t, "unit": rule.unit, "source": rule.source(), "cases": cases,
            "alerts_this_week": len(hits), "misses_known_attack": missed, "can_ship": all(c["passed"] for c in cases) and not missed}
