"""Service control policy evaluation with three answers: yes, no, and "the log does not say"."""

from __future__ import annotations

import ipaddress
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

MAX_CHARS = 10_240
MAX_PER_NODE = 10


class PolicyError(ValueError):
    pass


class _Missing:
    def __repr__(self) -> str:
        return "MISSING"


MISSING = _Missing()


@dataclass(frozen=True)
class Unknown:
    reason: str


Value = list[str] | _Missing | Unknown
Truth = bool | None


@dataclass
class Request:
    action: str
    resource: str | None
    context: dict[str, Value]


@dataclass
class Statement:
    index: int
    sid: str
    effect: str
    actions: list[str]
    not_actions: bool
    resources: list[str]
    not_resources: bool
    conditions: list[tuple[str, str, list[str]]]


@dataclass
class Policy:
    name: str
    document: dict[str, Any]
    statements: list[Statement]

    @property
    def size(self) -> int:
        return len(json.dumps(self.document, separators=(",", ":"), ensure_ascii=False))


@dataclass
class Check:
    operator: str
    key: str
    wanted: list[str]
    logged: Value
    result: Truth


@dataclass
class Decision:
    verdict: str
    node: str | None = None
    policy: str | None = None
    sid: str | None = None
    index: int | None = None
    checks: list[Check] = field(default_factory=list)


@lru_cache(maxsize=4096)
def _glob(pattern: str, ignore_case: bool = False) -> re.Pattern[str]:
    first, *rest = ["".join("." if c == "?" else re.escape(c) for c in part) for part in pattern.split("*")]
    # Atomic groups never backtrack, so a pattern with many stars cannot hold the server.
    middle = "".join(f"(?>.*?{part})" for part in rest[:-1] if part)
    body = first + middle + (f".*{rest[-1]}" if rest else "")
    return re.compile(body, re.IGNORECASE | re.DOTALL if ignore_case else re.DOTALL)


def _like(pattern: str, value: str) -> bool:
    return _glob(pattern).fullmatch(value) is not None


def _arn_like(pattern: str, value: str) -> bool:
    if pattern == "*":
        return True
    p, v = pattern.split(":", 5), value.split(":", 5)
    return len(p) == 6 and len(v) == 6 and all(_like(a, b) for a, b in zip(p, v, strict=True))


def _in_range(network: str, value: str) -> bool:
    if value == "aws-service-address":
        return network in ("0.0.0.0/0", "::/0")
    try:
        return ipaddress.ip_address(value) in ipaddress.ip_network(network, strict=False)
    except ValueError:
        return False


_POSITIVE = {
    "StringEquals": lambda p, v: p == v,
    "StringEqualsIgnoreCase": lambda p, v: p.lower() == v.lower(),
    "StringLike": _like,
    "ArnEquals": _arn_like,
    "ArnLike": _arn_like,
    "Bool": lambda p, v: p.lower() == v.lower(),
    "IpAddress": _in_range,
}
_NEGATED = {
    "StringNotEquals": "StringEquals",
    "StringNotEqualsIgnoreCase": "StringEqualsIgnoreCase",
    "StringNotLike": "StringLike",
    "ArnNotEquals": "ArnEquals",
    "ArnNotLike": "ArnLike",
    "NotIpAddress": "IpAddress",
}


def _split_operator(operator: str) -> tuple[str | None, str, bool]:
    qualifier = None
    if ":" in operator:
        qualifier, operator = operator.split(":", 1)
        if qualifier not in ("ForAllValues", "ForAnyValue"):
            raise PolicyError(f"Condition operator prefix {qualifier} does not exist")
    if_exists = operator.endswith("IfExists")
    base = operator.removesuffix("IfExists")
    if base not in _POSITIVE and base not in _NEGATED and base != "Null":
        raise PolicyError(f"Condition operator {operator} is not one this replay can evaluate")
    if base == "Null" and if_exists:
        raise PolicyError("Condition operator NullIfExists does not exist")
    return qualifier, base, if_exists


def check_condition(operator: str, key: str, wanted: list[str], logged: Value) -> Truth:
    qualifier, base, if_exists = _split_operator(operator)
    if isinstance(logged, Unknown):
        return None
    if base == "Null":
        return any((w.lower() == "true") == (logged is MISSING) for w in wanted)
    if logged is MISSING:
        if if_exists or qualifier == "ForAllValues":
            return True
        return qualifier is None and base in _NEGATED
    if any("${" in w for w in wanted):
        return None
    match = _POSITIVE[_NEGATED.get(base, base)]
    hits = [any(match(w, v) for w in wanted) != (base in _NEGATED) for v in logged]
    return all(hits) if qualifier == "ForAllValues" else any(hits)


def _all(results: Iterable[Truth]) -> Truth:
    unknown = False
    for r in results:
        if r is False:
            return False
        unknown = unknown or r is None
    return None if unknown else True


def _match_resource(s: Statement, resource: str | None) -> Truth:
    if "*" in s.resources:
        return not s.not_resources
    if resource is None:
        return None
    return any(_like(p, resource) for p in s.resources) != s.not_resources


def match_statement(s: Statement, req: Request) -> tuple[Truth, list[Check]]:
    hit = any(_glob(p, True).fullmatch(req.action) for p in s.actions) != s.not_actions
    if not hit:
        return False, []
    resource = _match_resource(s, req.resource)
    if resource is False:
        return False, []
    checks = []
    for operator, key, wanted in s.conditions:
        logged = req.context.get(key.lower(), Unknown("CloudTrail does not record this key"))
        checks.append(Check(operator, key, wanted, logged, check_condition(operator, key, wanted, logged)))
    return _all([resource, *(c.result for c in checks)]), checks


def decide(path: list[tuple[str, list[Policy]]], req: Request) -> Decision:
    """An explicit deny at any level wins; otherwise every level must allow the call."""
    unsure: Decision | None = None
    no_allow: Decision | None = None
    for node, policies in path:
        allowed: Truth = False
        for policy in policies:
            for s in policy.statements:
                truth, checks = match_statement(s, req)
                if truth is False:
                    continue
                found = Decision("DENY" if truth else "UNKNOWN", node, policy.name, s.sid, s.index, checks)
                if s.effect == "Deny":
                    if truth:
                        return found
                    unsure = unsure or found
                elif truth:
                    allowed = True
                elif allowed is False:
                    allowed = None
                    unsure = unsure or found
        if allowed is False:
            no_allow = no_allow or Decision("DENY", node)
    return no_allow or unsure or Decision("ALLOW")


def _texts(value: Any, where: str) -> list[str]:
    items = value if isinstance(value, list) else [value]
    if not items or not all(isinstance(i, str) and i for i in items):
        raise PolicyError(f"{where} must be text or a list of text")
    return items


def _either(body: dict[str, Any], name: str, where: str) -> tuple[list[str], bool]:
    if (name in body) == (f"Not{name}" in body):
        raise PolicyError(f"{where} needs {name} or Not{name}, and only one of them")
    negated = f"Not{name}" in body
    key = f"Not{name}" if negated else name
    return _texts(body[key], f"{key} in {where}"), negated


def _conditions(body: Any, where: str) -> list[tuple[str, str, list[str]]]:
    if not isinstance(body, dict):
        raise PolicyError(f"Condition in {where} must be an object")
    out = []
    for operator, keys in body.items():
        try:
            _, base, _ = _split_operator(operator)
        except PolicyError as e:
            raise PolicyError(f"{where}: {e}") from None
        if not isinstance(keys, dict):
            raise PolicyError(f"{operator} in {where} must hold condition keys")
        for key, raw in keys.items():
            values = [str(v).lower() if isinstance(v, bool) else v for v in (raw if isinstance(raw, list) else [raw])]
            wanted = _texts(values, f"{key} in {where}")
            if "IpAddress" in base:
                for w in wanted:
                    try:
                        ipaddress.ip_network(w, strict=False)
                    except ValueError:
                        raise PolicyError(f"{where}: {w} is not an address range") from None
            out.append((operator, key, wanted))
    return out


def load_json(text: str, what: str) -> Any:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as e:
        raise PolicyError(f"{what} is not valid JSON: {e.msg} at line {e.lineno}, column {e.colno}") from None
    except RecursionError:
        raise PolicyError(f"{what} is nested too deeply") from None
    except ValueError:
        raise PolicyError(f"{what} holds a number that is too long") from None
    if re.search(r"\\u[dD][89a-fA-F]", text):
        try:
            json.dumps(doc, ensure_ascii=False).encode()
        except UnicodeEncodeError:
            raise PolicyError(f"{what} holds a broken character") from None
    return doc


def parse_policy(text: str, name: str) -> Policy:
    doc = load_json(text, "The policy")
    body = doc.get("Statement") if isinstance(doc, dict) else None
    body = [body] if isinstance(body, dict) else body
    if not isinstance(body, list) or not body or not all(isinstance(s, dict) for s in body):
        raise PolicyError("The policy needs a Statement with at least one entry")
    statements = []
    for i, s in enumerate(body):
        sid = s.get("Sid") or f"statement {i + 1}"
        where = f"Statement {i + 1} ({s['Sid']})" if s.get("Sid") else f"Statement {i + 1}"
        if not isinstance(sid, str):
            raise PolicyError(f"Sid in {where} must be text")
        if s.get("Effect") not in ("Allow", "Deny"):
            raise PolicyError(f"Effect in {where} must be Allow or Deny")
        for banned in ("Principal", "NotPrincipal"):
            if banned in s:
                raise PolicyError(f"{where} has {banned}, which a service control policy cannot use")
        actions, not_actions = _either(s, "Action", where)
        resources, not_resources = _either(s, "Resource", where)
        conditions = _conditions(s.get("Condition", {}), where)
        statements.append(
            Statement(i, sid, s["Effect"], actions, not_actions, resources, not_resources, conditions)
        )
    return Policy(name, {**doc, "Statement": body}, statements)
