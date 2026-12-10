"""Old rule semantics, the converter, the new policy engine, and the replay comparison."""

from __future__ import annotations

import copy
import fnmatch
import hashlib
import re

from .data import ALERTS, LEGACY_RULES

MAX_PATTERN = 120
# A quantified group that itself contains a quantifier can backtrack exponentially.
_NESTED = re.compile(r"\([^)]*[+*{][^)]*\)\s*[+*{]")


def _parse(line: str) -> tuple[str, str, object]:
    if m := re.fullmatch(r"(\w+) = (.+)", line):
        return m[1], "=", m[2]
    if m := re.fullmatch(r"(\w+) in \((.+)\)", line):
        return m[1], "in", [v.strip() for v in m[2].split(",")]
    if m := re.fullmatch(r"(\w+) like (.+)", line):
        return m[1], "like", m[2]
    if m := re.fullmatch(r"(\w+) matches /(.+)/", line):
        return m[1], "matches", m[2]
    raise ValueError(f"cannot parse rule line: {line}")


def _legacy_match(alert: dict, line: str) -> bool:
    field, op, value = _parse(line)
    got = alert[field].lower()
    if op == "=":
        return got == value.lower()
    if op == "in":
        return got in [v.lower() for v in value]
    if op == "like":
        return fnmatch.fnmatchcase(got, value.lower())
    return re.search(value, alert[field], re.IGNORECASE) is not None


def convert(rule: dict) -> dict:
    """Literal line-by-line conversion: the first draft an engineer or script would produce."""
    conditions = []
    for line in rule["filter"]:
        field, op, value = _parse(line)
        if op == "=":
            conditions.append({"field": field, "op": "EQUALS", "value": value})
        elif op == "in":
            conditions.append({"field": field, "op": "IN", "value": value})
        elif op == "like":
            conditions.append({"field": field, "op": "CONTAINS", "value": value.strip("*")})
        else:
            conditions.append({"field": field, "op": "REGEX", "value": value})
    return {
        "id": rule["id"],
        "name": rule["name"],
        "conditions": conditions,
        "extract": copy.deepcopy(rule["extract"]),
        "group_by": list(rule["group_by"]),
        "window_min": rule["window_min"],
        "playbook": rule["playbook"],
    }


def _new_match(alert: dict, cond: dict) -> bool:
    got, value = alert[cond["field"]], cond["value"]
    if cond["op"] == "EQUALS":
        return got == value
    if cond["op"] == "IN":
        return got in value
    if cond["op"] == "CONTAINS":
        return value in got
    return re.search(value, got) is not None


def _group(hits: list[tuple[dict, tuple]], window: int) -> list[dict]:
    incidents: list[dict] = []
    open_by_key: dict[tuple, dict] = {}
    for alert, key in hits:
        inc = open_by_key.get(key)
        if inc is None or alert["minute"] - inc["start"] > window:
            inc = {"key": list(key), "start": alert["minute"], "alerts": []}
            open_by_key[key] = inc
            incidents.append(inc)
        inc["alerts"].append(alert["id"])
    return incidents


def run_legacy(rule: dict) -> list[dict]:
    hits = []
    for a in ALERTS:
        if not all(_legacy_match(a, line) for line in rule["filter"]):
            continue
        fields = dict(a)
        if ex := rule["extract"]:
            m = re.search(ex["pattern"], a[ex["field"]], re.IGNORECASE)
            fields.update({k: v for k, v in m.groupdict().items()} if m else {})
        hits.append((a, tuple(str(fields.get(g, "?")).lower() for g in rule["group_by"])))
    return _group(hits, rule["window_min"])


def run_new(policy: dict) -> list[dict]:
    hits = []
    for a in ALERTS:
        if not all(_new_match(a, c) for c in policy["conditions"]):
            continue
        fields = dict(a)
        if ex := policy["extract"]:
            m = re.search(ex["pattern"], a[ex["field"]])
            fields.update(m.groupdict() if m else {})
        # Group keys are case-folded by the new engine, so only matching and extraction can drift.
        hits.append((a, tuple(str(fields.get(g) or "?").lower() for g in policy["group_by"])))
    return _group(hits, policy["window_min"])


def compare(rule: dict, policy: dict) -> dict:
    old, new = run_legacy(rule), run_new(policy)
    old_ids = {i for inc in old for i in inc["alerts"]}
    new_ids = {i for inc in new for i in inc["alerts"]}
    old_sets = {(tuple(i["key"]), tuple(i["alerts"])) for i in old}
    new_sets = {(tuple(i["key"]), tuple(i["alerts"])) for i in new}
    same = len(old_sets & new_sets)
    return {
        "old_incidents": old,
        "new_incidents": new,
        "same": same,
        "total": len(old_sets),
        "missed": sorted(old_ids - new_ids),
        "extra": sorted(new_ids - old_ids),
        "parity": old_sets == new_sets,
    }


def slots(policy: dict) -> list[str]:
    """Places in a policy where a regex fix can go: each non-equality condition, plus extraction."""
    out = [str(i) for i, c in enumerate(policy["conditions"]) if c["op"] in ("CONTAINS", "REGEX")]
    return out + (["extract"] if policy["extract"] else [])


def apply_fix(policy: dict, slot: str, pattern: str) -> dict:
    p = copy.deepcopy(policy)
    if slot == "extract":
        if not p["extract"]:
            raise ValueError("this policy has no extraction")
        p["extract"]["pattern"] = pattern
    else:
        if slot not in slots(p):
            raise ValueError("that condition cannot take a regex")
        c = p["conditions"][int(slot)]
        c["op"], c["value"] = "REGEX", pattern
    return p


def check_pattern(policy: dict, slot: str, pattern: str) -> str | None:
    if not pattern or len(pattern) > MAX_PATTERN:
        return f"pattern is empty or longer than {MAX_PATTERN} characters"
    if _NESTED.search(pattern):
        return "nested quantifier: could hang the alert pipeline"
    try:
        compiled = re.compile(pattern)
    except re.error as e:
        return f"not a valid regular expression ({e})"
    if slot == "extract" and not set(policy["group_by"]) <= set(compiled.groupindex):
        return f"extraction must name the group(s) {', '.join(policy['group_by'])}"
    return None


def build_policy(rule: dict, fixes: dict[str, str]) -> dict:
    policy = convert(rule)
    for slot, pattern in fixes.items():
        if err := check_pattern(policy, slot, pattern):
            raise ValueError(err)
        policy = apply_fix(policy, slot, pattern)
    return policy


def ticket(policy: dict, incident: dict) -> dict:
    by_id = {a["id"]: a for a in ALERTS}
    alerts = [by_id[i] for i in incident["alerts"]]
    worst = min(alerts, key=lambda a: ["critical", "major", "minor", "warning", "info"].index(a["severity"]))
    seed = f"{policy['id']}|{'|'.join(incident['key'])}|{incident['start']}"
    return {
        "correlation_id": hashlib.sha256(seed.encode()).hexdigest()[:16],
        "short_description": f"{policy['name']}: {', '.join(incident['key'])} ({len(alerts)} alerts)",
        "urgency": {"critical": 1, "major": 2}.get(worst["severity"], 3),
        "cmdb_ci": worst["host"],
        "u_playbook": policy["playbook"],
        "work_notes": [f"{a['id']} {a['source']}: {a['summary']}" for a in alerts],
    }


def rule_by_id(rule_id: str) -> dict:
    for r in LEGACY_RULES:
        if r["id"] == rule_id:
            return r
    raise KeyError(rule_id)
