from __future__ import annotations

import copy

from .checks import RUN, budget, chain
from .model import dump, parse


def _set(node: object, path: str, value: object) -> None:
    parts = path.split(".")
    for p in parts[:-1]:
        node = node[int(p)] if isinstance(node, list) else node[p]
    if isinstance(node, list):
        node[int(parts[-1])] = value
    else:
        node[parts[-1]] = value


def apply_patch(d: dict, patch: list[tuple[str, object]]) -> dict:
    out = copy.deepcopy(d)
    for path, value in patch:
        _set(out, path, value)
    return out


def run_checks(d: dict) -> list[dict]:
    return [f for _name, fn in RUN for f in fn(d)]


def review(text: str) -> dict:
    d = parse(text)
    findings = run_checks(d)
    keyset = {(f["code"], f["title"]) for f in findings}
    for i, f in enumerate(findings, 1):
        f["id"] = f"R{i}"
        if f["kind"] == "config":
            alone = {(x["code"], x["title"]) for x in run_checks(apply_patch(d, f["patch"]))}
            f["verified"] = (f["code"], f["title"]) not in alone and alone <= keyset
        else:
            f["verified"] = None
    fixed = apply_patch(d, [p for f in findings if f["kind"] == "config" for p in f["patch"]])
    left = [f["code"] for f in run_checks(fixed) if f["kind"] == "config"]
    b, c = budget(d), chain(d)
    return {
        "title": d["title"], "service": d["service"], "deadline_ms": d["deadline_ms"], "slo": d["slo"], "budget": b, "chain": c, "findings": findings, "actions": sum(1 for f in findings if f["kind"] == "action"),
        "config": sum(1 for f in findings if f["kind"] == "config"), "ready": not findings, "after": {"chain": chain(fixed), "config_left": left, "document": dump(fixed), "original": dump(d)},
        "series": [round(e / d["traffic"]["requests_per_hour"] * 100, 3) for e in d["traffic"]["errors"]],
    }
