"""Find copy-pasted resources that should be one module call with for_each."""

from __future__ import annotations

import json
from collections import defaultdict

from .plan import Plan

IDENTITY_KEYS = {"bucket", "name", "id"}
MIN_GROUP = 3


def _shape(after: dict) -> str:
    tags = {k: v for k, v in (after.get("tags") or {}).items() if k != "Name"}
    body = {k: v for k, v in after.items() if k not in IDENTITY_KEYS and k != "tags"}
    return json.dumps({**body, "tags": tags}, sort_keys=True)


def find_duplicates(plan: Plan) -> list[dict]:
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for res in plan.resources.values():
        if res.live and res.name:
            groups[(res.type, _shape(res.after))].append(res.address)
    out = []
    for (rtype, _), addrs in sorted(groups.items()):
        if len(addrs) < MIN_GROUP:
            continue
        names = sorted(a.split(".", 1)[1] for a in addrs)
        out.append({"id": f"compose:{rtype}", "resource_type": rtype, "addresses": sorted(addrs),
                    "module_hcl": module_hcl(rtype, names),
                    "moved_hcl": moved_hcl(rtype, names),
                    "test_hcl": module_test(rtype, names),
                    "touched": len(addrs)})
    return out


def module_hcl(rtype: str, names: list[str]) -> str:
    short = rtype.split("_", 1)[1]
    keys = ", ".join(f'"{n}"' for n in names)
    return (f'module "{short}_set" {{\n  source   = "./modules/{short}"\n'
            f'  for_each = toset([{keys}])\n  name     = each.key\n}}\n')


def moved_hcl(rtype: str, names: list[str]) -> str:
    short = rtype.split("_", 1)[1]
    return "\n".join(f'moved {{\n  from = {rtype}.{n}\n  to   = module.{short}_set["{n}"].{rtype}.this\n}}\n'
                     for n in names)


def module_test(rtype: str, names: list[str]) -> str:
    short = rtype.split("_", 1)[1]
    return (f'run "{short}_set_has_every_instance" {{\n  command = plan\n  assert {{\n'
            f'    condition     = length(module.{short}_set) == {len(names)}\n'
            f'    error_message = "expected {len(names)} {rtype} instances"\n  }}\n}}\n')
