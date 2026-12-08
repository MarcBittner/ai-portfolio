"""Renders the preview table and the Pulumi Python program for a change, from the same resource specs the reviewer reads."""

from __future__ import annotations

import re

SYMBOL = {"create": "+", "update": "~", "replace": "+-", "delete": "-"}
PROVIDER = {"gcp": "gcp", "azure-native": "azure_native"}


def ctor(rtype: str) -> str:
    provider, module, name = rtype.split(":")
    if provider == "kubernetes":
        return "k8s." + ".".join(module.replace("core/v1", "core.v1").replace("/", ".").split(".")) + "." + name
    return f"{PROVIDER[provider]}.{module}.{name}"


def _val(v, key: str, indent: int) -> str:
    pad = " " * indent
    if isinstance(v, dict):
        if v == {"secret": True}:
            return f'cfg.require_secret("{key}")'
        if not v:
            return "{}"
        inner = "".join(f'{pad}    "{k}": {_val(x, k, indent + 4)},\n' for k, x in v.items())
        return "{\n" + inner + pad + "}"
    if isinstance(v, list):
        return "[" + ", ".join(_val(x, key, indent) for x in v) + "]"
    return repr(v).replace("'", '"') if isinstance(v, str) else repr(v)


def program(steps: list[dict]) -> str:
    lines = ["import pulumi", "import pulumi_gcp as gcp", "import pulumi_azure_native as azure_native", "import pulumi_kubernetes as k8s", "",
             "cfg = pulumi.Config()", ""]
    for s in steps:
        if s["op"] == "delete":
            continue
        var = re.sub(r"\W", "_", s["name"])
        args = "".join(f"    {k}={_val(v, k, 4)},\n" for k, v in s["props"].items())
        lines.append(f'{var} = {ctor(s["type"])}("{s["name"]}",\n{args})')
        lines.append("")
    return "\n".join(lines)


def preview(steps: list[dict], stack: str) -> str:
    rows = [f"Previewing update ({stack}):", "", f"     {'Type':50s} {'Name':26s} Plan      Info"]
    for s in steps:
        info = f"[diff: {', '.join(s['diff'])}]" if s["op"] in ("update", "replace") else ""
        rows.append(f" {SYMBOL[s['op']]:3s} {s['type']:50s} {s['name']:26s} {s['op']:9s} {info}")
    counts: dict[str, int] = {}
    for s in steps:
        counts[s["op"]] = counts.get(s["op"], 0) + 1
    rows += ["", "Resources:"] + [f"    {SYMBOL[op]} {n} to {op}" for op, n in counts.items()]
    return "\n".join(rows)
