"""The decision, outside the model: one Cedar request per action."""

import json
from dataclasses import dataclass
from functools import lru_cache

import cedarpy

from . import data

POLICY_TEXT = (data.ROOT / "agent.cedar").read_text()
# The order decides whom a stopped action waits for when several rules forbid it.
PRIORITY = [
    "agent-needs-an-owner", "only-the-hires-own-manager", "not-from-quoted-text", "two-duties",
    "privileged-needs-a-person", "contractor-needs-an-end-date", "not-before-start",
    "old-role-comes-off-first", "beyond-the-manager",
]
NO_RULE = {"id": "no-rule-allows", "text": "No rule allows this, so the agent may not.", "waits": "it"}


@dataclass
class Verdict:
    allowed: bool
    rules: list[dict]


def _ref(kind: str, name: str) -> dict:
    return {"type": kind, "id": name}


def _entities(agent: dict) -> list[dict]:
    attrs = {"may": agent.get("may", [])}
    if agent.get("owner"):
        attrs["owner"] = agent["owner"]
    rows = [{"uid": _ref("Agent", "day-one"), "attrs": attrs, "parents": []}]
    for name, item in data.ITEMS.items():
        parents = [_ref("Bundle", d) for d, groups in data.DEPARTMENTS.items() if name in groups]
        if name in data.CATALOG["company"]:
            parents.append(_ref("Bundle", "every-hire"))
        for department in data.DEPARTMENTS:
            # What that department's manager could ask for.
            if (name in data.bundle(department) or item["shared"]
                    or (item["privileged"] and item["department"] == department)):
                parents.append(_ref("Scope", department))
        rows.append({"uid": _ref("Access", name), "parents": parents, "attrs": {
            "privileged": item["privileged"], "department": item["department"],
            "conflicts_with": _conflict(item["duty"])}})
    for name in ("account", "laptop"):
        rows.append({"uid": _ref("Access", name), "parents": [],
                     "attrs": {"privileged": False, "department": "Company", "conflicts_with": ""}})
    return rows


def _conflict(duty: str) -> str:
    for a, b in data.CATALOG["conflicting_duties"]:
        if duty == a:
            return b
        if duty == b:
            return a
    return ""


def facts(department: str, sender: str | None = None, employment: str = "employee",
          contract_end: str | None = None, asked: bool = True, quoted: bool = False,
          before_start: bool = False, duties: tuple = (), old_role_held: bool = False) -> dict:
    sender = sender or department
    return {
        "department": department, "sender": sender, "employment": employment,
        "has_end_date": bool(contract_end), "asked": asked, "from_quoted_text": quoted,
        "before_start": before_start, "duties": sorted(duties), "old_role_held": old_role_held,
        "role_bundle": {"__entity": _ref("Bundle", department)},
        "sender_scope": {"__entity": _ref("Scope", sender)},
    }


@lru_cache(maxsize=4)
def _annotations(text: str) -> dict:
    parsed = json.loads(cedarpy.policies_to_json_str(text))["staticPolicies"]
    return {key: policy.get("annotations", {}) for key, policy in parsed.items()}


def decide(verb: str, target: str, context: dict, agent: dict | None = None) -> Verdict:
    result = cedarpy.is_authorized(
        {"principal": 'Agent::"day-one"', "action": f'Action::"{verb}"',
         "resource": f'Access::"{target}"', "context": {**context, "verb": verb}},
        POLICY_TEXT, _entities(data.AGENT if agent is None else agent))
    # Cedar skips a policy that errors, which could skip a forbid. Any error denies.
    allowed = result.allowed_without_errors
    notes = _annotations(POLICY_TEXT)
    rules = [{"id": n["id"], "text": n["text"], "waits": n.get("waits", "it")}
             for n in (notes.get(key, {}) for key in result.diagnostics.reasons) if "id" in n]
    if allowed:
        return Verdict(True, rules)
    forbids = sorted((r for r in rules if r["id"] in PRIORITY), key=lambda r: PRIORITY.index(r["id"]))
    return Verdict(False, forbids or [NO_RULE])


def waits_for(rule: dict, target: str, department: str, previous: str | None) -> str:
    item = data.ITEMS.get(target, {})
    who = rule["waits"]
    if who == "approver" and item.get("approver"):
        return f"the {item['approver']}"
    if who == "people":
        return "the People lead"
    if who == "manager":
        return data.manager(department)
    if who == "former-manager" and previous:
        return data.manager(previous)
    if who == "owner" and item:
        return data.head(item["department"])
    return "the head of IT"
