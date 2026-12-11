"""Render a resource dict as Terraform-style HCL, and diff two renderings."""

from __future__ import annotations

import difflib
import json


def _val(v, indent: int = 2) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if isinstance(v, int | float):
        return str(v)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{k} = {_val(x)}" for k, x in v.items()) + " }"
    if all(not isinstance(x, dict | list) for x in v):
        return "[" + ", ".join(_val(x) for x in v) + "]"
    pad = " " * (indent + 2)
    return "[\n" + "".join(f"{pad}{_val(x)},\n" for x in v) + " " * indent + "]"


def render(res: dict | None) -> str:
    if res is None:
        return ""
    lines = [f'resource "{res["type"]}" "{res["name"]}" {{']
    lines += [f"  {k} = {_val(v)}" for k, v in res.items() if k not in ("type", "name")]
    return "\n".join(lines + ["}"]) + "\n"


def unified(path: str, before: str, after: str) -> str:
    a = before.splitlines(keepends=True)
    b = after.splitlines(keepends=True)
    return "".join(difflib.unified_diff(a, b, f"a/{path}" if before else "/dev/null", f"b/{path}" if after else "/dev/null", n=2))
