"""Proposes edits to the policy and tests each one in both directions before anyone sees it."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from time import monotonic
from typing import Any

from .org import Org
from .policy import MISSING, Decision, Request, parse_policy
from .replay import CaseResult, Group, Result, Scenario, run, wrong_partitions
from .trail import Call

# Services that hand data back to whoever may start them.
FRONT_DOORS = {
    "athena.amazonaws.com": ["athena:StartQueryExecution", "athena:GetQueryResults"],
    "redshift-data.amazonaws.com": ["redshift-data:ExecuteStatement", "redshift-data:GetStatementResult"],
    "cloudformation.amazonaws.com": ["cloudformation:CreateStack", "cloudformation:UpdateStack"],
}
# These trust a caller or an address as a whole. A clean test only means that no listed case covers them.
WIDE = {"exempt-caller", "add-address"}
NETWORK_KEYS = {"aws:sourcevpc", "aws:sourcevpce", "aws:sourceip", "aws:vpceorgid", "aws:vpceaccount"}


@dataclass
class Candidate:
    kind: str
    label: str
    detail: str
    policy: str
    fixes: bool = False
    opens: list[str] = field(default_factory=list)
    breaks: list[str] = field(default_factory=list)
    also_fixes: list[str] = field(default_factory=list)
    holds: list[str] = field(default_factory=list)

    @property
    def wide(self) -> bool:
        return self.kind in WIDE

    @property
    def safe(self) -> bool:
        return self.fixes and not self.opens and not self.breaks and not self.wide


Edit = Callable[[dict[str, Any], dict[str, Any]], None]


def _list(holder: dict[str, Any], key: str) -> list[str]:
    if not isinstance(holder.get(key), list):
        holder[key] = [holder[key]] if key in holder else []
    return holder[key]


def _add_condition(statement: dict[str, Any], operator: str, key: str, value: str) -> None:
    keys = statement.setdefault("Condition", {}).setdefault(operator, {})
    actual = next((k for k in keys if k.lower() == key.lower()), key)
    values = _list(keys, actual)
    if value not in values:
        values.append(value)


def _find(statement: dict[str, Any], key: str) -> tuple[str, str] | None:
    for operator, keys in statement.get("Condition", {}).items():
        for k in keys:
            if k.lower() == key and "Not" in operator:
                return operator, k
    return None


def _exempt_caller(caller: str) -> Edit:
    def edit(_: dict[str, Any], s: dict[str, Any]) -> None:
        found = _find(s, "aws:principalarn")
        _add_condition(s, found[0] if found else "ArnNotLikeIfExists", "aws:PrincipalArn", caller)

    return edit


def _via_service(front_doors: list[str]) -> Edit:
    def edit(_: dict[str, Any], s: dict[str, Any]) -> None:
        s.setdefault("Condition", {}).setdefault("BoolIfExists", {})["aws:ViaAWSService"] = "false"
        if front_doors:
            actions = _list(s, "Action")
            actions.extend(a for a in front_doors if a not in actions)

    return edit


def _fix_partition(partition: str) -> Edit:
    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [walk(v) for v in node]
        if isinstance(node, str) and node.startswith("arn:"):
            parts = node.split(":", 2)
            return ":".join(["arn", partition, parts[2]]) if len(parts) == 3 else node
        return node

    def edit(doc: dict[str, Any], _: dict[str, Any]) -> None:
        doc["Statement"] = walk(doc["Statement"])

    return edit


def _partition_words(org: Org) -> tuple[str, str]:
    detail = "The exemption is there, but spelled for another partition, so it can never match anyone."
    return f"Write the ARNs for {org.partition}", detail


def _append(operator: str, key: str, value: str) -> Edit:
    return lambda _, s: _add_condition(s, operator, key, value)


def _name_resource(arn: str) -> Edit:
    def edit(_: dict[str, Any], s: dict[str, Any]) -> None:
        values = [*_list(s, "NotResource"), arn] if "NotResource" in s else [arn]
        kept = {("NotResource" if k == "Resource" else k): (values if "Resource" in k else v) for k, v in s.items()}
        s.clear()
        s.update(kept)

    return edit


def _ideas(org: Org, call: Call, request: Request, decision: Decision, statement: dict[str, Any], services: set[str]):
    """Yields (kind, label, detail, edit), narrowest first."""
    ctx = request.context
    caller = ctx["aws:principalarn"]
    caller = caller[0] if isinstance(caller, list) else None
    keys = {c.key.lower() for c in decision.checks}
    role = org.roles.get(caller or "")
    owner = ctx["aws:resourceaccount"]

    if wrong_partitions(statement, org):
        yield ("fix-partition", *_partition_words(org), _fix_partition(org.partition))
    outside = isinstance(owner, list) and not org.node(owner[0])
    if outside and keys & {"aws:resourceorgid", "aws:resourceaccount"} and request.resource:
        bucket = request.resource.split("/")[0] + "/*"
        if "NotAction" not in statement and statement.get("Resource") in ("*", ["*"], None):
            yield (
                "name-resource",
                f"Leave out {bucket.rsplit(':', 1)[-1]}",
                "Names the one outside bucket this job needs. Every other outside bucket stays refused.",
                _name_resource(bucket),
            )
    elif keys & NETWORK_KEYS:
        service = call.invoked_by
        if service and role and role.used_by_service == service:
            yield (
                "exempt-service-role",
                "Exempt this one service role",
                f"The map lists this role for {service} alone. Check that its trust policy names no one else.",
                _exempt_caller(caller),
            )
            return
        if service:
            doors = [a for s in sorted(services) for a in FRONT_DOORS.get(s, []) if "Action" in statement]
            if doors:
                yield (
                    "allow-via-service-close-front-door",
                    "Allow calls a service makes for the caller, and guard who may start them",
                    f"Adds aws:ViaAWSService, and puts {' and '.join(doors)} under the same network rule.",
                    _via_service(doors),
                )
            yield (
                "allow-via-service",
                "Allow calls a service makes for the caller",
                "Adds aws:ViaAWSService only. Whoever may start the service may still read through it.",
                _via_service([]),
            )
        elif isinstance(ctx["aws:sourcevpc"], list) and org.endpoints.get(ctx["aws:sourcevpce"][0]):
            for key, value in (("aws:sourcevpc", ctx["aws:sourcevpc"][0]), ("aws:sourcevpce", ctx["aws:sourcevpce"][0])):
                found = _find(statement, key)
                if found:
                    yield (
                        "add-network",
                        f"List {call.network}",
                        f"Adds {value} to the networks the rule already trusts.",
                        _append(*found, value),
                    )
        elif isinstance(ctx["aws:sourceip"], list) and (found := _find(statement, "aws:sourceip")):
            address = ctx["aws:sourceip"][0]
            yield (
                "add-address",
                f"List the address {address}",
                "Trusts whoever holds this address. Check who that is before you use it.",
                _append(*found, f"{address}/{128 if ':' in address else 32}"),
            )
    if caller and ctx["aws:principalarn"] is not MISSING:
        yield (
            "exempt-caller",
            "Exempt the whole role" if ":role/" in caller else "Exempt the caller",
            "The quick way out: the rule stops looking at this caller, wherever its keys are used.",
            _exempt_caller(caller),
        )


def _build(s: Scenario, call: Call | None, request: Request | None, decision: Decision | None) -> list[Candidate]:
    if not (call and request and decision) or decision.sid is None or decision.policy != s.policy_name:
        return []
    doc = parse_policy(s.policy_text, s.policy_name).document
    if doc["Statement"][decision.index]["Effect"] != "Deny":
        return []
    services = {c.invoked_by for c in s.calls if c.invoked_by}
    out: list[Candidate] = []
    for kind, label, detail, edit in _ideas(s.org, call, request, decision, doc["Statement"][decision.index], services):
        new = copy.deepcopy(doc)
        edit(new, new["Statement"][decision.index])
        out.append(Candidate(kind, label, detail, json.dumps(new, indent=2)))
    return out


def _broken(r: Result) -> dict[tuple[str, str], str]:
    hit = (g for g in r.groups if g.status in ("refused", "unknown"))
    return {(g.caller, a): f"{g.name}: {a}" for g in hit for a in g.actions} | {
        ("case", c.name): c.name for c in r.must_work if c.refused
    }


def _undecided(r: Result, caller: str) -> int:
    return sum(g.calls for g in r.groups if g.caller == caller and g.status == "unknown")


def _test(s: Scenario, before: Result, c: Candidate, fixed: Callable[[Result], bool]) -> Candidate:
    after = run(s.with_policy(c.policy))
    was_open = {t.name for t in before.theft if t.open}
    c.fixes = fixed(after)
    c.opens = [t.name for t in after.theft if t.open and t.name not in was_open]
    was_broken = _broken(before)
    c.breaks = sorted({label for key, label in _broken(after).items() if key not in was_broken})
    left = {g.name for g in after.groups if g.status == "refused"} | {m.name for m in after.must_work if m.refused}
    gone = {g.name for g in before.groups if g.status == "refused"} | {m.name for m in before.must_work if m.refused}
    c.also_fixes = sorted(gone - left)
    c.holds = after.holds
    return c


def candidates(s: Scenario, group: Group, before: Result | None = None) -> list[Candidate]:
    if group.workload is None:
        return []
    before = before or run(s)
    built = _build(s, group.call, group.request, group.decision)

    def fixed(after: Result) -> bool:
        same = any(g.caller == group.caller and g.status == "refused" and g.sid == group.sid for g in after.groups)
        return not same and _undecided(after, group.caller) <= _undecided(before, group.caller)

    return [c for c in (_test(s, before, c, fixed) for c in built) if c.fixes]


def case_candidates(s: Scenario, case: CaseResult, before: Result | None = None) -> list[Candidate]:
    before = before or run(s)

    def fixed(after: Result) -> bool:
        return not any(c.name == case.name and c.refused for c in after.must_work)

    built = _build(s, case.call, case.request, case.decision)
    return [c for c in (_test(s, before, c, fixed) for c in built) if c.fixes]


def _options(s: Scenario, before: Result) -> Iterator[tuple[str, Candidate]]:
    for g in before.groups:
        if g.status == "refused":
            yield from ((g.name, c) for c in candidates(s, g, before))
    for case in before.must_work:
        if case.refused:
            yield from ((case.name, c) for c in case_candidates(s, case, before))
    # A misspelled partition can sit in a rule that breaks nobody on this target.
    doc = parse_policy(s.policy_text, s.policy_name).document
    if wrong_partitions(doc, s.org):
        _fix_partition(s.org.partition)(doc, {})
        c = Candidate("fix-partition", *_partition_words(s.org), json.dumps(doc, indent=2))
        yield "The rule as written", _test(s, before, c, lambda _: True)


def apply_safe(s: Scenario, seconds: float = 12.0) -> tuple[str, list[dict[str, str]], bool]:
    """Applies, one at a time, the first repair that fixes something and costs nothing. False: time ran out."""
    steps: list[dict[str, str]] = []
    stop = monotonic() + seconds
    while monotonic() < stop:
        pick = next(((n, c) for n, c in _options(s, run(s)) if c.safe and c.policy != s.policy_text), None)
        if pick is None:
            return s.policy_text, steps, True
        name, chosen = pick
        steps.append({"for": ", ".join(chosen.also_fixes) or name, "label": chosen.label, "detail": chosen.detail})
        s = s.with_policy(chosen.policy)
    return s.policy_text, steps, False
