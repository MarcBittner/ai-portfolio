"""Each fix is a change to one pasted file and the text that a person carries back to the real place."""

import json
import re
from collections.abc import Callable
from datetime import datetime, timedelta

from pydantic import BaseModel, Field

from . import sheet as sheets
from .firewall import Group

TTL = 300


class Fix(BaseModel):
    label: str
    file: str
    where: str
    text: str
    patch: Callable[[str], str] = Field(exclude=True)


def when(moment: datetime) -> str:
    return f"{moment:%a} {moment.day} {moment:%b %Y, %H:%M}"


def apply(files: dict, finding_id: str) -> tuple[dict, Fix]:
    from .check import analyse

    fix = next((f.fix for f in analyse(files).findings if f.id == finding_id and f.fix), None)
    if fix is None:
        raise LookupError(finding_id)
    return files | {fix.file: fix.patch(files[fix.file])}, fix


def hosts_line(name: str, address, dns) -> Fix:
    note = f"# Company DNS says {dns}. Better: correct that\n# record, then drop this line.\n" if dns else ""
    return Fix(
        label="Carry the hosts line over", file="sheet", where="Hosts file of the new server",
        text=f"{note}{address}\t{name}",
        patch=lambda text: sheets.add(text, ("new_server", "hosts"), [f"{name}: {address}"]),
    )


def lower_ttl(steps: list[int], ttl_seconds: int, start: datetime) -> Fix:
    def patch(text):
        for index in steps:
            text = sheets.put(text, ("steps", index, "dns_ttl_seconds"), str(TTL))
        return text

    deadline = when(start - timedelta(seconds=ttl_seconds))
    return Fix(
        label=f"Lower the DNS TTL to {TTL} seconds", file="sheet", where="DNS zone, before the move",
        text=f"Set the TTL of the record to {TTL} before {deadline}.\n"
             f"Caches keep the old TTL for up to {-(-ttl_seconds // 60)} minutes after you change it.",
        patch=patch,
    )


def smoke_checks(entries: list[str]) -> Fix:
    return Fix(
        label=f"Add {len(entries)} checks to the smoke test", file="sheet", where="Smoke test list",
        text="\n".join(entries),
        patch=lambda text: sheets.add(text, ("smoke_checks",), entries),
    )


def _hcl(value) -> str:
    return json.dumps(value).replace("${", "$${").replace("%{", "%%{")


def keep_value(resource: dict) -> Fix | None:
    """Write the real value into the code, so that Terraform has no reason to replace the resource."""
    change = resource["change"]
    paths = change.get("replace_paths") or []
    before, hidden = change.get("before") or {}, change.get("before_sensitive") or {}
    names = [path[0] for path in paths if isinstance(path, list) and len(path) == 1]
    if "create" not in change["actions"] or not names or len(names) != len(paths):
        return None
    for name in names:
        value = before.get(name)
        nested = isinstance(value, dict) or (isinstance(value, list) and any(isinstance(v, dict | list) for v in value))
        secret = hidden is True or (isinstance(hidden, dict) and re.search("true", json.dumps(hidden.get(name))))
        if value is None or nested or secret:
            return None

    def patch(text):
        plan = json.loads(text)
        target = next(c for c in plan["resource_changes"] if c.get("address") == resource["address"])["change"]
        unknown = target.get("after_unknown") or {}
        after = dict(target.get("after") or {})
        after |= {k: target["before"][k] for k in names}
        after |= {k: v for k, v in target["before"].items() if unknown.get(k)}
        target["after"], target["after_unknown"] = after, {}
        target["actions"] = ["no-op"] if after == target["before"] else ["update"]
        target.pop("replace_paths", None)
        return json.dumps(plan, indent=2)

    lines = "\n".join(f"  {name} = {_hcl(before[name])}" for name in names)
    return Fix(
        label=f"Write the real {' and '.join(names)} into the code", file="plan", where=resource["address"],
        text=f"# In {resource['address']}. These are the values it has in Azure today.\n{lines}\n"
             "# Then run terraform plan again: it has to show no replacement here.",
        patch=patch,
    )


def _free_priority(group: Group, direction: str, below: int) -> int | None:
    used = {r.priority for r in group.rules if r.direction == direction}
    return next((p for p in range(min(below - 1, 4096), 99, -1) if p not in used), None)


def allow_rule(denied: list[tuple[Group, int]], direction: str, sources: list, target, port: int, label: str):
    """A rule for exactly these addresses and this port, placed just before the one that blocks."""
    side = direction.removesuffix("bound").lower()
    other = str(sources[0]) if side == "in" else str(target)
    name = re.sub(r"[^0-9a-zA-Z]+", "-", f"allow-{side}-{other}-{port}")
    texts, added = [], []
    for group, below in denied:
        priority = _free_priority(group, direction.lower(), below)
        if priority is None:
            return None
        values = {
            "name": name, "priority": priority, "direction": direction, "access": "Allow", "protocol": "Tcp",
            "source_port_range": "*", "destination_port_range": str(port),
        }
        if len(sources) == 1:
            values["source_address_prefix"] = str(sources[0])
        else:
            values["source_address_prefixes"] = [str(s) for s in sources]
        values["destination_address_prefix"] = str(target)
        if not group.inline:
            values |= {"resource_group_name": group.resource_group or "the group's resource group",
                       "network_security_group_name": group.name}
        width = max(map(len, values))
        body = "\n".join(f"  {key:<{width}} = {_hcl(value)}" for key, value in values.items())
        if group.inline:
            texts.append(f"# Inside the security group {group.name}, which keeps its rules inline.\n"
                         f"security_rule {{\n{body}\n}}")
        else:
            label_name = name.replace("-", "_")
            texts.append(f'resource "azurerm_network_security_rule" "{label_name}" {{\n{body}\n}}')
        added.append((group, values))

    def patch(text):
        plan = json.loads(text)
        for group, values in added:
            if group.inline:
                for c in plan["resource_changes"]:
                    after = (c.get("change") or {}).get("after") or {}
                    if c.get("type") == "azurerm_network_security_group" and after.get("name") == group.name:
                        after["security_rule"].append(values)
            else:
                plan["resource_changes"].append({
                    "address": f"azurerm_network_security_rule.{name.replace('-', '_')}", "mode": "managed",
                    "type": "azurerm_network_security_rule", "name": name.replace("-", "_"),
                    "change": {"actions": ["create"], "before": None, "after": values, "after_unknown": {"id": True}},
                })
        return json.dumps(plan, indent=2)

    return Fix(label=label, file="plan", where="Terraform", text="\n\n".join(texts), patch=patch)
