"""What a job would have to change to pass, and what that change is worth."""

import copy
import re
from typing import Any

from .rules import MAPS, NODE_FIELDS, listed, number, read

X86_ONLY = re.compile(r"(x86_64|amd64)\.whl$", re.I)


def libraries(settings: dict, cluster: str) -> list[str]:
    """Wheel and jar files of the tasks on this cluster."""
    found = []
    for task in settings.get("tasks") or []:
        if isinstance(task, dict) and cluster in (task.get("job_cluster_key"), f"task:{task.get('task_key')}"):
            for lib in task.get("libraries") or []:
                if isinstance(lib, dict):
                    found += [v for k, v in lib.items() if k in ("whl", "jar") and isinstance(v, str)]
    return found


def _fact(node_types: dict, node: Any) -> dict:
    fact = node_types.get(node) if isinstance(node, str) else None
    return fact if isinstance(fact, dict) else {}


def suggest(rule: dict, path: str, spec: dict, node_types: dict, libs: list[str]) -> dict:
    """How to ask for a new value: {kind, options, value, why}. `value` is only set when a rule can choose it."""
    kind, current = rule.get("type"), read(spec, path)
    if kind == "fixed":
        return {"kind": "set", "options": [], "value": rule.get("value"), "why": "The policy allows one value only."}
    if kind == "forbidden":
        return {"kind": "remove", "options": [], "value": None, "why": "The policy wants this field left out."}
    if kind == "range":
        low, high, now = number(rule.get("minValue")), number(rule.get("maxValue")), number(current)
        value = rule.get("defaultValue")
        if now is not None and high is not None and now > high:
            value = rule["maxValue"]
        elif now is not None and low is not None and now < low:
            value = rule["minValue"]
        return {"kind": "number", "options": [], "value": value, "why": "The nearest value inside the range."}
    if kind == "allowlist" and path in NODE_FIELDS:
        return _suggest_node(listed(rule), _fact(node_types, current), node_types, libs)
    if kind == "allowlist":
        return {"kind": "choose", "options": listed(rule), "value": rule.get("defaultValue"), "why": ""}
    why = f"Has to match {rule.get('pattern')}" if kind == "regex" else "Only the team knows the right value."
    return {"kind": "text", "options": [], "value": rule.get("defaultValue"), "why": why}


def _suggest_node(options: list, now: dict, node_types: dict, libs: list[str]) -> dict:
    out = {"kind": "choose", "options": options, "value": None, "why": "Choose a node type from the new list."}
    if not now:
        return out
    bound = [lib.rsplit("/", 1)[-1] for lib in libs if X86_ONLY.search(lib)]
    known = [(n, f) for n in options if (f := _fact(node_types, n))]
    large = [(n, f) for n, f in known if f["vcpus"] >= now["vcpus"] and f["memory_gb"] >= now["memory_gb"]]
    fits = [(n, f) for n, f in large if not bound or f["arch"] == "x86_64"]
    if fits:
        out["value"] = min(fits, key=lambda x: (x[1]["usd_per_hour"], x[0]))[0]
        out["why"] = "The cheapest type on the new list with at least the same cores and memory."
    elif large and bound:
        out["why"] = (
            f"No type fits. {bound[0]} is built for x86_64 only, and each large enough type on the new list is arm64."
        )
    else:
        out["why"] = "No type on the new list has as many cores and as much memory."
    return out


def apply_fix(spec: dict, values: dict[str, Any]) -> dict:
    """A copy of the spec with new values. None takes the field out."""
    new = copy.deepcopy(spec)
    for path, value in values.items():
        head, _, rest = path.partition(".")
        parts = [head, rest] if head in MAPS and rest else path.split(".")
        box: Any = new
        for i, part in enumerate(parts[:-1]):
            if isinstance(box, list):
                box = box[int(part)] if part.isdigit() and int(part) < len(box) else {}
            else:
                if not isinstance(box.get(part), dict | list):
                    if value is None:
                        break
                    box[part] = {}
                box = box[part]
            if not isinstance(box, dict | list):
                raise ValueError(f"{'.'.join(parts[: i + 1])} cannot be changed")
        else:
            if isinstance(box, dict):
                if value is None:
                    box.pop(parts[-1], None)
                else:
                    box[parts[-1]] = value
        if path == "autoscale.max_workers" and value is not None:
            new.pop("num_workers", None)
            low = number(new["autoscale"].get("min_workers"))
            new["autoscale"]["min_workers"] = min(int(low), int(number(value) or 1)) if low is not None else 1
    return new


def clean_value(rule: dict, raw: Any) -> Any:
    """What a visitor typed, as the type the rule wants."""
    if rule.get("type") == "range":
        n = number(raw)
        if n is None:
            return raw
        return int(n) if n == int(n) else n
    if rule.get("type") == "fixed":
        return rule.get("value")
    return None if rule.get("type") == "forbidden" else raw


def node_notes(before: dict, after: dict, node_types: dict, libs: list[str]) -> list[str]:
    old, new = _fact(node_types, before.get("node_type_id")), _fact(node_types, after.get("node_type_id"))
    if not old or not new or before.get("node_type_id") == after.get("node_type_id"):
        return []
    notes = []
    if old["arch"] != new["arch"]:
        bound = [lib.rsplit("/", 1)[-1] for lib in libs if X86_ONLY.search(lib)]
        tail = f" {bound[0]} is built for x86_64 only, so the team needs a new build first." if bound else ""
        change = f"Changes the processor from {old['arch']} to {new['arch']}."
        notes.append(f"{change} Test it once outside production.{tail}")
    if new["memory_gb"] < old["memory_gb"]:
        notes.append(f"Less memory for each node: {new['memory_gb']:g} GB instead of {old['memory_gb']:g} GB.")
    if new["vcpus"] < old["vcpus"]:
        notes.append(f"Fewer cores for each node: {new['vcpus']} instead of {old['vcpus']}.")
    return notes


def monthly_saving(before: dict, after: dict, node_types: dict, hours: Any) -> float | None:
    """Node hours of the last 30 days times the difference in hourly rate. It assumes the same run time."""
    old, new = _fact(node_types, before.get("node_type_id")), _fact(node_types, after.get("node_type_id"))
    used = number(hours)
    if not old or not new or used is None or before.get("node_type_id") == after.get("node_type_id"):
        return None
    return round(used * (old["usd_per_hour"] - new["usd_per_hour"]), 2)
