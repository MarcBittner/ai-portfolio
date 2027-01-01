"""Reads `terraform show -json` output and keeps what can stop a job: policies and who may use them."""

import json
from dataclasses import dataclass, field
from typing import Any

from .rules import BadDefinition, parse_definition

POLICY, PERMISSIONS = "databricks_cluster_policy", "databricks_permissions"


class BadPlan(ValueError):
    pass


@dataclass
class PolicyChange:
    address: str
    name: str
    policy_id: str | None
    action: str  # unchanged, update, create, delete, replace
    before: dict[str, dict] | None
    after: dict[str, dict] | None
    unknown: str = ""  # why the new definition cannot be read
    forced_by: list[str] = field(default_factory=list)
    renamed_to: str | None = None
    moves: list[tuple[str, str]] = field(default_factory=list)  # Terraform addresses, old and new


@dataclass
class AccessChange:
    address: str
    policy_id: str
    before: list[dict]
    after: list[dict]
    unknown: bool
    moved: "AccessChange | None" = None  # what it becomes when moved blocks keep the policy


@dataclass
class Plan:
    add: int
    change: int
    destroy: int
    policies: list[PolicyChange]
    access: list[AccessChange]
    other: list[dict]


def _action(actions: Any) -> str:
    known = {
        ("no-op",): "unchanged",
        ("read",): "unchanged",
        ("update",): "update",
        ("create",): "create",
        ("delete",): "delete",
        ("delete", "create"): "replace",
        ("create", "delete"): "replace",
    }
    key = tuple(actions) if isinstance(actions, list) and all(isinstance(a, str) for a in actions) else ()
    if key not in known:
        raise BadPlan(f"The plan has an action this check does not know: {json.dumps(actions)[:80]}")
    return known[key]


def _definition(side: dict | None, unknown: Any) -> tuple[dict[str, dict] | None, str]:
    if side is None:
        return None, ""
    if isinstance(unknown, dict) and unknown.get("definition"):
        return None, "The new definition is only known after the apply."
    if side.get("policy_family_id"):
        return None, "The policy builds on a policy family, and the family's own rules are not in the plan."
    try:
        return parse_definition(side.get("definition")), ""
    except BadDefinition as e:
        return None, str(e)


def _entries(side: dict | None) -> list[dict]:
    rows = (side or {}).get("access_control") or []
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def _hidden(unknown: Any) -> bool:
    """Is a part of the access list only known after the apply?"""
    rows = unknown.get("access_control") if isinstance(unknown, dict) else None
    return rows is True or isinstance(rows, list) and any(isinstance(r, dict) and any(r.values()) for r in rows)


def read_plan(raw: Any) -> Plan:
    if not isinstance(raw, dict) or not isinstance(raw.get("resource_changes"), list):
        raise BadPlan("This is not plan JSON. Use `terraform show -json tfplan` or Terragrunt's --json-out-dir.")
    if not str(raw.get("format_version", "")).startswith("1."):
        raise BadPlan("This check reads plan format 1.x only.")
    if raw.get("errored"):
        raise BadPlan("Terraform marked this plan as failed. Fix the plan first.")
    policies, access, other, granted = [], [], [], []
    add = change = destroy = 0
    for item in raw["resource_changes"]:
        if not isinstance(item, dict) or not isinstance(item.get("change"), dict):
            raise BadPlan("An entry under resource_changes is not complete.")
        if item.get("mode") == "data":
            continue
        box, kind, address = item["change"], item.get("type"), str(item.get("address", ""))
        action = _action(box.get("actions"))
        add += action in ("create", "replace")
        destroy += action in ("delete", "replace")
        change += action == "update"
        before = box.get("before") if isinstance(box.get("before"), dict) else None
        after = box.get("after") if isinstance(box.get("after"), dict) else None
        unknown = box.get("after_unknown")
        if kind == POLICY:
            new, why = _definition(after, unknown)
            old, _ = _definition(before, None)
            paths = box.get("replace_paths") if isinstance(box.get("replace_paths"), list) else []
            policies.append(
                PolicyChange(
                    address=address,
                    name=str((after or before or {}).get("name") or address),
                    policy_id=(before or {}).get("id"),
                    action=action,
                    before=old,
                    after=new,
                    unknown=why,
                    forced_by=[".".join(map(str, p)) for p in paths if isinstance(p, list)],
                )
            )
        elif kind == PERMISSIONS and (before or {}).get("cluster_policy_id"):
            policy_id = before["cluster_policy_id"]
            access.append(AccessChange(address, policy_id, _entries(before), _entries(after), _hidden(unknown)))
        elif kind == PERMISSIONS and action == "create":
            granted.append(AccessChange(address, "", [], _entries(after), _hidden(unknown)))
        elif action != "unchanged":
            other.append({"address": address, "action": action})
    _pair_renames(policies, access, granted)
    return Plan(add, change, destroy, policies, access, other)


def _index(address: str) -> str:
    return address[address.find("[") :] if address.endswith("]") and "[" in address else ""


def _pair_renames(policies: list[PolicyChange], access: list[AccessChange], granted: list[AccessChange]) -> None:
    """A delete and a create of the same policy name is one policy whose Terraform address changed."""
    created = [p for p in policies if p.action == "create"]
    for gone in (p for p in policies if p.action == "delete"):
        twins = [p for p in created if p.name == gone.name]
        if len(twins) != 1 or sum(p.action == "delete" and p.name == gone.name for p in policies) != 1:
            continue
        new = twins[0].address
        gone.renamed_to, gone.after, gone.unknown = new, twins[0].after, twins[0].unknown
        gone.moves = [(gone.address, new)]
        for a in (a for a in access if a.policy_id == gone.policy_id):
            same = [g for g in granted if _index(g.address) and _index(g.address) == _index(new)]
            gone.moves += [(a.address, g.address) for g in same]
            if len(same) == 1:
                a.moved = AccessChange(a.address, a.policy_id, a.before, same[0].after, same[0].unknown)
            else:  # the new list cannot be told apart from others, or there is none
                a.moved = AccessChange(a.address, a.policy_id, a.before, [], True)
