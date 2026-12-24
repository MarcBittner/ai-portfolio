"""The part of AWS policy evaluation that decides whether someone can damage an audit trail.

Every choice under doubt goes against the defender: an Allow with a condition that cannot
be evaluated counts, a Deny with one does not.
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Statement:
    sid: str
    effect: str
    actions: tuple[str, ...]
    not_actions: bool
    resources: tuple[str, ...]
    not_resources: bool
    principals: tuple[str, ...] | None
    condition: dict
    source: str


@dataclass(frozen=True)
class Actor:
    arn: str
    account: str
    is_root: bool = False

    @property
    def account_id(self) -> str:
        return self.arn.split(":")[4]


@dataclass
class Target:
    arn: str
    account: str
    # Resource policy statements; [] means none grant anything, None means the plan does not say.
    policy: list[Statement] | None = field(default_factory=list)
    # Some administration is never granted outside the owning account, whatever the policy says.
    owner_only: bool = False
    # A KMS key policy must itself allow the request (or delegate to the account).
    policy_required: bool = False


@dataclass(frozen=True)
class Decision:
    allowed: bool
    why: str
    unverified: bool = False


def _many(value) -> tuple[str, ...]:
    if value is None:
        return ()
    return tuple(str(v) for v in value) if isinstance(value, list) else (str(value),)


def _principals(value) -> tuple[str, ...]:
    if isinstance(value, dict):
        return _many(value.get("AWS"))
    return _many(value)


def statements(document: dict, source: str) -> list[Statement]:
    raw = document.get("Statement", [])
    raw = raw if isinstance(raw, list) else [raw]
    out = []
    for i, s in enumerate(raw):
        if not isinstance(s, dict):
            continue
        out.append(
            Statement(
                sid=str(s.get("Sid") or f"statement {i + 1}"),
                effect=str(s.get("Effect", "")),
                actions=_many(s.get("Action", s.get("NotAction"))),
                not_actions="NotAction" in s,
                resources=_many(s.get("Resource", s.get("NotResource", "*"))),
                not_resources="NotResource" in s,
                principals=_principals(s["Principal"]) if "Principal" in s else None,
                condition=s.get("Condition") if isinstance(s.get("Condition"), dict) else {},
                source=source,
            )
        )
    return out


def like(pattern: str, value: str, ignore_case: bool = False) -> bool:
    # fnmatch compiles stars so that a pasted pattern cannot make matching backtrack for minutes.
    regex = fnmatch.translate(pattern.replace("[", "[[]"))
    return re.match(regex, value, re.IGNORECASE if ignore_case else 0) is not None


def _condition(condition: dict, actor: Actor) -> bool | None:
    """True or False when every clause can be evaluated, otherwise None."""
    known = {"aws:principalarn": actor.arn, "aws:principalaccount": actor.account_id}
    unknown = False
    for operator, clauses in condition.items():
        negated = "Not" in operator
        base = operator.replace("Not", "")
        supported = ("ArnLike", "ArnEquals", "StringLike", "StringEquals")
        if base not in supported or not isinstance(clauses, dict):
            unknown = True
            continue
        for key, patterns in clauses.items():
            value = known.get(key.lower())
            if value is None:
                unknown = True
                continue
            if base == "StringEquals":
                hit = value in _many(patterns)
            else:
                hit = any(like(p, value) for p in _many(patterns))
            if hit == negated:
                return False
    return None if unknown else True


def _covers(s: Statement, action: str, arn: str) -> bool:
    action_hit = any(like(a, action, ignore_case=True) for a in s.actions)
    resource_hit = any(like(r, arn) for r in s.resources)
    return action_hit != s.not_actions and resource_hit != s.not_resources


def _names(s: Statement, actor: Actor) -> str | None:
    """How a resource policy principal reaches this actor: "direct", "account" or not at all."""
    if s.principals is None:  # NotPrincipal: an Allow may include this actor, a Deny is not credited
        return "account" if s.effect == "Allow" else None
    for p in s.principals or ():
        if p == "*" or p == actor.arn:
            return "direct"
        if p in (actor.account_id, f"arn:aws:iam::{actor.account_id}:root"):
            return "account"
    return None


def _label(s: Statement) -> str:
    return f'"{s.sid}" in {s.source}'


def decide(
    action: str,
    target: Target,
    actor: Actor,
    identity: list[Statement],
    scps: list[Statement],
    identity_unknown: bool = False,
) -> Decision:
    cross = target.account != actor.account
    if cross and target.owner_only:
        return Decision(False, "AWS grants this only inside the owning account.")
    resource = [s for s in target.policy or [] if _covers(s, action, target.arn) and _names(s, actor)]
    unproven = []
    for s in [*scps, *identity, *resource]:
        if s.effect != "Deny" or not _covers(s, action, target.arn):
            continue
        outcome = _condition(s.condition, actor)
        if outcome:
            return Decision(False, f"Explicit deny: {_label(s)}.")
        if outcome is None:
            unproven.append(_label(s))

    def allows(s: Statement) -> bool:
        return s.effect == "Allow" and _condition(s.condition, actor) is not False

    by_identity = next((s for s in identity if allows(s) and _covers(s, action, target.arn)), None)
    by_resource = next((s for s in resource if allows(s)), None)
    direct = next((s for s in resource if allows(s) and _names(s, actor) == "direct"), None)
    identity_ok = actor.is_root or by_identity is not None
    identity_why = "the account root" if actor.is_root else by_identity and _label(by_identity)

    if cross:
        ok = identity_ok and by_resource is not None
        why = (
            f"Allowed by {identity_why} and by {_label(by_resource)}."
            if ok
            else "Another account owns this and its resource policy gives this principal nothing."
            if by_resource is None
            else "The resource policy trusts the account, but no identity policy allows it."
        )
    elif target.policy_required:
        ok = direct is not None or (by_resource is not None and identity_ok)
        why = (
            f"Allowed by key policy {_label(by_resource)}."
            if ok
            else "The key policy or the identity policy does not allow it."
        )
    else:
        ok = identity_ok or direct is not None
        why = f"Allowed by {identity_why or _label(direct)}." if ok else "No statement allows it."

    if not ok:
        missing_resource = target.policy is None and (cross or target.policy_required)
        if missing_resource or (identity_unknown and not cross):
            return Decision(False, "The plan does not show the policy, so this cannot be ruled out.", True)
        return Decision(False, why)
    if unproven:
        why += f" A deny with a condition this tool cannot evaluate was not counted: {', '.join(unproven)}."
    return Decision(True, why)
