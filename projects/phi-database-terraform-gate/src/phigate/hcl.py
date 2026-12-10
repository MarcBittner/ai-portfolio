"""Renders the edited resources as Terraform text so the fix reads like a pull request."""

from __future__ import annotations

import difflib
import json


def _value(v) -> str:
    if isinstance(v, str) and v.startswith("aws_"):
        return v
    if isinstance(v, list):
        return "[" + ", ".join(_value(x) for x in v) + "]"
    return json.dumps(v)


def block(rtype: str, name: str, attrs: dict) -> list[str]:
    lines = [f'resource "{rtype}" "{name}" {{']
    for k, v in attrs.items():
        if v is None or v == []:
            continue
        if k in ("ingress", "parameter"):
            for item in v:
                lines.append(f"  {k} {{")
                lines += [f"    {ik} = {_value(iv)}" for ik, iv in item.items() if iv not in (None, [])]
                lines.append("  }")
        elif k == "tags":
            lines.append("  tags = { " + ", ".join(f"{tk} = {json.dumps(tv)}" for tk, tv in v.items()) + " }")
        else:
            lines.append(f"  {k} = {_value(v)}")
    return lines + ["}"]


def diff(plan: dict, patched: dict) -> str:
    out: list[str] = []
    for old, new in zip(plan["resource_changes"], patched["resource_changes"], strict=True):
        a, b = old["change"].get("after") or {}, new["change"].get("after") or {}
        if a == b:
            continue
        name = old["address"].split(".")[-1]
        path = f"database/{name}.tf"
        out += difflib.unified_diff(block(old["type"], name, a), block(new["type"], name, b), f"a/{path}", f"b/{path}", lineterm="", n=20)
    return "\n".join(out)
