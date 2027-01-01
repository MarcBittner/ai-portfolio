"""The cluster policy language: does this cluster spec pass this policy definition?

Three answers, not two. UNKNOWN is for what cannot be decided from the files, and it is never read as a pass.
"""

import json
import math
from dataclasses import dataclass
from typing import Any

from .matcher import PatternNotSupported, full_match

PASS, REFUSED, UNKNOWN = "pass", "refused", "unknown"
MISSING = object()
MAX_RULES = 300
MAX_DEFINITION = 30_000  # characters
MAX_ELEMENTS = 100
LIMITS = ("allowlist", "blocklist", "regex", "range", "unlimited")
MAPS = ("spark_conf", "custom_tags", "spark_env_vars")
# The platform gives these a value of its own when a spec leaves them out.
FILLED_BY_PLATFORM = ("driver_node_type_id", "data_security_mode", "enable_elastic_disk", "runtime_engine")
NODE_FIELDS = ("node_type_id", "driver_node_type_id")


class BadDefinition(ValueError):
    pass


@dataclass(frozen=True)
class Verdict:
    path: str
    rule_path: str
    state: str
    rule: dict
    value: Any
    reason: str


def parse_definition(raw: Any) -> dict[str, dict]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, RecursionError) as e:
            raise BadDefinition("The policy definition is not valid JSON.") from e
    if not isinstance(raw, dict) or not all(isinstance(r, dict) for r in raw.values()):
        raise BadDefinition("A policy definition is a JSON object with one rule for each field.")
    if len(raw) > MAX_RULES or len(json.dumps(raw)) > MAX_DEFINITION:
        raise BadDefinition("The policy definition is too large for this check.")
    return raw


def read(spec: Any, path: str) -> Any:
    """The value at a dotted path. Keys of spark_conf, custom_tags and spark_env_vars contain dots themselves."""
    head, _, rest = path.partition(".")
    if isinstance(spec, dict) and head in MAPS and rest:
        box = spec.get(head)
        return box.get(rest, MISSING) if isinstance(box, dict) else MISSING
    at = spec
    for part in path.split("."):
        if isinstance(at, dict):
            at = at.get(part, MISSING)
        elif isinstance(at, list) and part.isdigit() and int(part) < len(at):
            at = at[int(part)]
        else:
            return MISSING
        if at is MISSING or at is None:
            return MISSING
    return at


def same(a: Any, b: Any) -> bool:
    def text(x: Any) -> str:
        return str(x).lower() if isinstance(x, bool) else str(x)

    return text(a) == text(b)


def number(x: Any) -> float | None:
    if isinstance(x, bool):
        return None
    try:
        n = float(x)
    except (TypeError, ValueError, OverflowError):
        return None
    return n if math.isfinite(n) else None


def show(x: Any) -> str:
    return x if isinstance(x, str) else json.dumps(x, default=str)


def brief(x: Any) -> str:
    text = show(x)
    return text if len(text) <= 120 else text[:117] + "..."


def listed(rule: dict) -> list:
    values = rule.get("values")
    return values if isinstance(values, list) else []


def limit_accepts(rule: dict, value: Any) -> tuple[str, str]:
    kind = rule["type"]
    if kind == "unlimited":
        return PASS, "No limit on the value."
    if kind in ("allowlist", "blocklist"):
        values = listed(rule)
        hit = any(same(value, v) for v in values)
        if not hit and any(str(v).startswith("auto:") for v in values):
            return UNKNOWN, "The list holds an alias such as auto:latest-lts, and only the workspace can resolve it."
        ok = hit == (kind == "allowlist")
        where = "on the blocked" if hit else "not on the allowed"
        return (PASS, "") if ok else (REFUSED, f"{brief(value)} is {where} list.")
    if kind == "range":
        low, high, n = number(rule.get("minValue")), number(rule.get("maxValue")), number(value)
        if n is None:
            return REFUSED, f"{brief(value)} is not a number."
        if high is not None and n > high:
            return REFUSED, f"{brief(value)} is above the maximum of {high:g}."
        if low is not None and n < low:
            return REFUSED, f"{brief(value)} is below the minimum of {low:g}."
        return PASS, ""
    pattern = rule.get("pattern")
    if not isinstance(pattern, str):
        return UNKNOWN, "The rule has no pattern."
    try:
        ok = full_match(pattern, show(value))
    except PatternNotSupported as e:
        return UNKNOWN, f"This check cannot read the pattern: {e}."
    return (PASS, "") if ok else (REFUSED, f"{brief(value)} does not match the pattern {pattern}")


def _judge_one(rule: dict, value: Any, spec: dict, path: str) -> tuple[str, str]:
    kind = rule.get("type")
    absent = value is MISSING
    if kind == "fixed":
        if absent or same(value, rule.get("value")):
            return PASS, "Left out, so the policy fills it in." if absent else ""
        return REFUSED, f"{brief(value)} is set, and the policy fixes it to {brief(rule.get('value'))}."
    if kind == "forbidden":
        return (PASS, "") if absent else (REFUSED, "The policy does not allow this field to be set.")
    if kind not in LIMITS:
        return UNKNOWN, f"This check does not know the rule type {brief(kind)}."
    if not absent:
        return limit_accepts(rule, value)
    if rule.get("isOptional") is True:
        return PASS, "Left out, and the rule is optional."
    if "defaultValue" in rule and spec.get("apply_policy_default_values") is True:
        return limit_accepts(rule, rule["defaultValue"])
    if path in NODE_FIELDS and read(spec, "instance_pool_id") is not MISSING:
        return UNKNOWN, "The node type comes from the instance pool, which is not in the files."
    if path in FILLED_BY_PLATFORM or path.startswith("aws_attributes."):
        return UNKNOWN, "The job leaves this out and the platform fills it in. Only the workspace knows the value."
    return REFUSED, "The job does not set this field, and a limit without isOptional makes it required."


def _expand(rule_path: str, definition: dict, spec: dict) -> list[str]:
    """Each element a wildcard rule covers, less those that have a rule of their own."""
    if ".*" not in rule_path:
        return [rule_path]
    head, _, tail = rule_path.partition(".*")
    items = read(spec, head)
    count = len(items) if isinstance(items, list) else 0
    if count > MAX_ELEMENTS:
        raise ValueError("a list in a cluster is too long")
    paths = [f"{head}.{i}{tail}" for i in range(count)]
    return [p for p in paths if p not in definition]


def judge(definition: dict[str, dict], spec: dict, cluster_type: str = "job") -> list[Verdict]:
    out = []
    for rule_path, rule in definition.items():
        for path in _expand(rule_path, definition, spec):
            if path == "dbus_per_hour":
                value, answer = MISSING, (UNKNOWN, "The hourly rate in DBUs is worked out by the workspace.")
            else:
                value = cluster_type if path == "cluster_type" else read(spec, path)
                answer = _judge_one(rule, value, spec, path)
            shown = None if value is MISSING else value
            out.append(Verdict(path, rule_path, answer[0], rule, shown, answer[1]))
    return out
