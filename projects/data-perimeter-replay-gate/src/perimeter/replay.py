"""Replays logged calls through the organization's policies, before and after one change."""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import timedelta
from itertools import pairwise
from statistics import median
from typing import Any

from pydantic import BaseModel, Field

from .org import Org, Workload, parse_org
from .policy import (
    MAX_CHARS,
    MAX_PER_NODE,
    MISSING,
    Decision,
    Policy,
    PolicyError,
    Request,
    Unknown,
    decide,
    parse_policy,
)
from .trail import Call, read_records


class Acceptance(BaseModel):
    caller: str
    actions: list[str] = Field(min_length=1, max_length=200)
    by: str = Field(min_length=2, max_length=80)
    reason: str = Field(min_length=10, max_length=400)


@dataclass
class Group:
    id: str
    status: str
    caller: str
    name: str
    workload: Workload | None
    calls: int
    actions: list[str]
    networks: list[str]
    first: str
    last: str
    gap_hours: float | None
    why: str
    node: str | None
    policy: str | None
    sid: str | None
    trace: list[dict[str, Any]]
    example: dict[str, Any]
    note: str = ""
    decision: Decision = field(default_factory=lambda: Decision("DENY"), repr=False)
    call: Call | None = field(default=None, repr=False)
    request: Request | None = field(default=None, repr=False)

    @property
    def on_failure(self) -> str:
        return self.workload.on_failure if self.workload else "unlisted"


@dataclass
class CaseResult:
    name: str
    why: str
    verdict: str
    stopped_by: str
    call: Call | None = field(default=None, repr=False)
    request: Request | None = field(default=None, repr=False)
    decision: Decision | None = field(default=None, repr=False)

    @property
    def open(self) -> bool:
        return self.verdict != "DENY"

    @property
    def refused(self) -> bool:
        return self.verdict != "ALLOW"


@dataclass
class Result:
    go: bool
    holds: list[str]
    groups: list[Group]
    theft: list[CaseResult]
    must_work: list[CaseResult]
    gaps: list[dict[str, Any]]
    counts: dict[str, int]
    size: int
    window: tuple[str, str] | None
    disagree: int


@dataclass
class Scenario:
    policy_text: str
    org: Org
    calls: list[Call]
    target: str
    days: int
    policy_name: str = "data-perimeter"
    accepted: list[Acceptance] = field(default_factory=list)
    log_hash: str = ""

    @classmethod
    def load(cls, policy_text: str, org_text: str, records: list[Any], target: str, days: int, **rest: Any) -> Scenario:
        org = parse_org(org_text)
        digest = hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()
        return cls(policy_text, org, read_records(records, org), target, days, log_hash=digest, **rest)

    def with_policy(self, text: str) -> Scenario:
        return replace(self, policy_text=text)


def _show(value: Any) -> str:
    if value is MISSING:
        return "not present"
    if isinstance(value, Unknown):
        return f"cannot tell: {value.reason}"
    return ", ".join("an AWS service address" if v == "aws-service-address" else v for v in value)


def _trace(decision: Decision) -> list[dict[str, Any]]:
    return [
        {"operator": c.operator, "key": c.key, "wanted": c.wanted, "logged": _show(c.logged), "result": c.result}
        for c in decision.checks
    ]


def explain(call: Call, request: Request, decision: Decision, org: Org) -> str:
    keys = {c.key.lower() for c in decision.checks}
    open_checks = [c for c in decision.checks if c.result is None]
    if decision.verdict == "UNKNOWN":
        if open_checks:
            c = open_checks[0]
            return f"The rule tests {c.key}, and the log cannot settle it: {_show(c.logged).removeprefix('cannot tell: ')}."
        return "The rule names resources, and the record does not say which resource was used."
    if decision.sid is None:
        return f"No policy attached at {decision.node} allows {request.action}."
    owner = request.context["aws:resourceaccount"]
    if keys & {"aws:resourceorgid", "aws:resourceaccount"} and isinstance(owner, list) and not org.node(owner[0]):
        return f"The bucket belongs to account {owner[0]}, which is outside the organization."
    service = call.invoked_by
    ctx = request.context
    if service and ctx["aws:viaawsservice"] == ["false"]:
        return (
            f"{service} makes this call with a role of its own. It comes from a service address, not from a listed "
            "network, and it does not count as a call made on a caller's behalf."
        )
    if service:
        return (
            f"{service} makes this call for the caller. The caller did use a private endpoint, but that is not "
            "carried over to calls a service makes, so the rule sees no VPC."
            if ctx["aws:sourceip"] is MISSING
            else f"{service} makes this call for the caller, and the rule sees no VPC and no listed address."
        )
    vpc = ctx["aws:sourcevpc"]
    if isinstance(vpc, list):
        return f"The call comes from {call.network}, which the rule does not list."
    return f"The call comes from {call.network}, which is none of the listed networks."


def _judge(s: Scenario, proposed: Policy | None):
    attached = s.org.parsed_policies()
    paths: dict[str, list[tuple[str, list[Policy]]]] = {}
    seen: dict[str, Decision] = {}

    def judge(account: str, request: Request, key: str | None) -> Decision:
        memo = f"{account}|{key}" if key else None
        if memo and memo in seen:
            return seen[memo]
        if account not in paths:
            path = []
            for node in s.org.path(account):
                here = [attached[p] for p in node.policies if proposed is None or p != proposed.name]
                if proposed is not None and (node.id == s.target or proposed.name in node.policies):
                    here.append(proposed)
                path.append((node.name, here))
            paths[account] = path
        d = decide(paths[account], request)
        if memo:
            seen[memo] = d
        return d

    return judge


def _key(request: Request) -> str:
    if not hasattr(request, "_memo"):
        items = sorted((k, repr(v)) for k, v in request.context.items())
        request._memo = f"{request.action}|{request.resource}|{items}|{id(request.context.role)}"  # type: ignore
    return request._memo  # type: ignore


def _case(case: Any, judge: Any, org: Org) -> CaseResult:
    """A chain of calls works only if every link works, so one certain refusal stops it."""
    first_unknown = None
    try:
        calls = read_records(case.records, org)
    except PolicyError as e:
        raise PolicyError(f'Case "{case.name}": {e}') from None
    for call in calls:
        if call.exempt:
            continue
        for request in call.requests:
            d = judge(call.account, request, None)
            if d.verdict == "DENY":
                by = f"{request.action} refused by {d.sid or 'a missing allow'} at {d.node}"
                return CaseResult(case.name, case.why, "DENY", by, call, request, d)
            if d.verdict == "UNKNOWN":
                first_unknown = first_unknown or CaseResult(
                    case.name, case.why, "UNKNOWN", explain(call, request, d, org), call, request, d
                )
    return first_unknown or CaseResult(case.name, case.why, "ALLOW", "")


def _workload(org: Org, caller: str) -> Workload | None:
    return next((w for w in org.workloads if w.caller == caller), None)


def _signature_note(group: Group, accepted: list[Acceptance]) -> tuple[bool, str]:
    mine = [a for a in accepted if a.caller == group.caller]
    if not mine:
        return False, ""
    if group.workload:
        return False, "A listed workload needs a repair. Take it off the workload list first if it is retired."
    signed = {action for a in mine for action in a.actions}
    extra = sorted(set(group.actions) - signed)
    if extra:
        return False, f"The rule now also refuses {', '.join(extra)}, which was not signed for."
    used = [a for a in mine if set(a.actions) & set(group.actions)]
    return True, "Refused on purpose. " + " ".join(f"Signed by {a.by}: {a.reason}" for a in used)


def run(s: Scenario) -> Result:
    target = s.org.node(s.target)
    if target is None:
        raise ValueError(f"The target {s.target or '(empty)'} is not a node in the organization map")
    if not 1 <= s.days <= 400:
        raise ValueError("The window must be 1 to 400 days")
    proposed = parse_policy(s.policy_text, s.policy_name)
    now, then = _judge(s, None), _judge(s, proposed)

    end = s.calls[-1].time if s.calls else None
    window = [c for c in s.calls if end and c.time > end - timedelta(days=s.days)]
    counts = {"in_window": len(window), "judged": 0, "exempt": 0, "already_failing": 0, "refused": 0, "unknown": 0}
    disagree = 0
    buckets: dict[tuple[str, str, str], list[tuple[Call, Request, Decision]]] = defaultdict(list)
    seen_callers: set[str] = set()
    for call in window:
        if call.exempt:
            counts["exempt"] += 1
            continue
        if not s.org.under(call.account, s.target):
            continue
        counts["judged"] += 1
        if call.failed:
            counts["already_failing"] += 1
            continue
        seen_callers.add(call.caller)
        if any(now(call.account, r, _key(r)).verdict == "DENY" for r in call.requests):
            disagree += 1
        worst: tuple[Request, Decision] | None = None
        for r in call.requests:
            d = then(call.account, r, _key(r))
            if d.verdict == "DENY" or (d.verdict == "UNKNOWN" and worst is None):
                worst = (r, d)
                if d.verdict == "DENY":
                    break
        if worst:
            refused = worst[1].verdict == "DENY"
            counts["refused" if refused else "unknown"] += 1
            status = "refused" if refused else "unknown"
            buckets[(call.caller, status, worst[1].sid or "")].append((call, *worst))

    groups = []
    for (caller, status, sid), hits in buckets.items():
        call, request, decision = hits[0]
        times = [h[0].time for h in hits]
        # Calls minutes apart belong to one run of the job, so only the gaps between runs count.
        gaps = [g for a, b in pairwise(times) if (g := (b - a).total_seconds() / 3600) >= 1]
        workload = _workload(s.org, caller)
        g = Group(
            id=hashlib.sha256(f"{caller}|{status}|{sid}".encode()).hexdigest()[:10],
            status=status,
            caller=caller,
            name=workload.name if workload else caller.rsplit("/", 1)[-1],
            workload=workload,
            calls=len(hits),
            actions=sorted({h[1].action for h in hits}),
            networks=sorted({h[0].network for h in hits}),
            first=times[0].isoformat(),
            last=times[-1].isoformat(),
            gap_hours=round(median(gaps), 1) if gaps else None,
            why=explain(call, request, decision, s.org),
            node=decision.node,
            policy=decision.policy,
            sid=decision.sid,
            trace=_trace(decision),
            example=call.raw,
            decision=decision,
            call=call,
            request=request,
        )
        if status == "refused":
            signed, g.note = _signature_note(g, s.accepted)
            if signed:
                g.status = "accepted"
        groups.append(g)
    order = {"silent": 0, "pages": 1, "unlisted": 2}
    groups.sort(key=lambda g: (g.status == "accepted", order[g.on_failure], g.gap_hours or 1e9, g.name))

    in_scope = lambda case: s.org.under(case.account, s.target)
    theft = [_case(c, then, s.org) for c in s.org.must_not_work if in_scope(c)]
    must_work = [_case(c, then, s.org) for c in s.org.must_work if in_scope(c)]
    gaps_found = [
        {"name": w.name, "owner": w.owner, "every_hours": w.every_hours}
        for w in s.org.workloads
        if s.org.under(w.account, s.target) and w.caller not in seen_callers
    ]
    holds = _holds(s, proposed, groups, theft, must_work, gaps_found, counts)
    return Result(
        go=not holds,
        holds=holds,
        groups=groups,
        theft=theft,
        must_work=must_work,
        gaps=gaps_found,
        counts=counts,
        size=proposed.size,
        window=(window[0].time.isoformat(), window[-1].time.isoformat()) if window else None,
        disagree=disagree,
    )


def _n(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def wrong_partitions(body: Any, org: Org) -> list[str]:
    found = set(re.findall(r'"arn:([^:"*?]+):', json.dumps(body)))
    return sorted(f"arn:{p}:" for p in found - {org.partition})


def _holds(s: Scenario, p: Policy, groups: Any, theft: Any, must_work: Any, gaps: Any, counts: Any) -> list[str]:
    out = []
    refused = [g for g in groups if g.status == "refused"]
    unknown = [g for g in groups if g.status == "unknown"]
    blocked = [c for c in must_work if c.refused]
    still_open = [c for c in theft if c.open]
    if refused:
        out.append(f"{_n(len(refused), 'caller that works', 'callers that work')} today would be refused.")
    if blocked:
        out.append(f"{_n(len(blocked), 'case', 'cases')} that must keep working would fail.")
    if still_open:
        out.append(f"{_n(len(still_open), 'theft path stays', 'theft paths stay')} open.")
    if not theft:
        out.append("No theft case covers this target, so nothing shows that the rule does its job.")
    if unknown:
        out.append(f"For {_n(len(unknown), 'caller', 'callers')} the log cannot tell which way the rule goes.")
    if gaps:
        out.append(f"{_n(len(gaps), 'listed workload has', 'listed workloads have')} no call in this log window.")
    if not counts["judged"]:
        out.append("The log holds no call from this target.")
    for prefix in wrong_partitions(p.document, s.org):
        out.append(f"The rule names {prefix} but this organization is in {s.org.partition}, so that part never matches.")
    if p.size > MAX_CHARS:
        out.append(f"The policy has {p.size:,} characters. The quota is 10,240.")
    node = s.org.node(s.target)
    if p.name not in node.policies and len(node.policies) >= MAX_PER_NODE:
        out.append(f"{node.name} already has {MAX_PER_NODE} policies attached, which is the quota.")
    return out
