"""Rank findings by what an attacker gains: each fix is simulated and the paths recounted."""

from __future__ import annotations

from . import checks, graph
from .repo import SENSITIVE, Repo

SEVERITY = {"critical": 40, "high": 25, "medium": 12, "low": 4}


def fixed_copy(files: dict[str, str], keys: list[str]) -> tuple[Repo, dict[str, list[str]]]:
    repo = Repo(files)
    diffs = {}
    for key in keys:
        rule, address = key.split(":", 1)
        diffs[key] = checks.apply_fix(repo, checks.Finding(rule, address))
    return repo, diffs


def _path_id(path: list[graph.Edge]) -> str:
    return " > ".join([path[0].src, *(e.dst for e in path)])


def analyze(files: dict[str, str], approved: list[str] | None = None) -> dict:
    approved = approved or []
    repo, _ = fixed_copy(files, approved)
    found = checks.findings(repo)
    paths = graph.paths(repo)
    ids = {_path_id(p) for p in paths}

    items = []
    for finding in found:
        rule = checks.RULES[finding.rule]
        after = {_path_id(p) for p in graph.paths(fixed_copy(files, [*approved, finding.key])[0])}
        broken = ids - after
        on = [p for p in paths if any(finding.key in e.needs for e in p)]
        weight = sum(SENSITIVE[repo.data_class(p[-1].dst)] for p in paths if _path_id(p) in broken)
        score = SEVERITY[rule.severity] + 6 * weight + 15 * len(on)
        items.append({
            "key": finding.key, "rule": finding.rule, "address": finding.address, "title": rule.title,
            "cis": rule.cis, "severity": rule.severity, "stride": rule.stride, "effort": rule.effort,
            "detect": rule.detect, "fix": rule.fix, "paths_on": len(on), "paths_broken": len(broken),
            "score": score, "file": repo.resources[finding.address].file, "line": repo.resources[finding.address].line,
        })
    items.sort(key=lambda i: (-i["score"], i["effort"] != "S", i["key"]))
    for number, item in enumerate(items, 1):
        item["id"] = f"B{number}"

    by_key = {i["key"]: i["id"] for i in items}
    return {
        "resources": len(repo.resources),
        "paths": [{
            "id": f"P{n}", "target": p[-1].dst, "data": repo.data_class(p[-1].dst),
            "steps": [{"from": e.src, "to": e.dst, "how": e.how, "technique": e.technique,
                       "fixes": [by_key[k] for k in e.needs if k in by_key]} for e in p],
        } for n, p in enumerate(paths, 1)],
        "backlog": items,
        "sensitive": [{"address": a, "data": repo.data_class(a),
                       "paths": sum(1 for p in paths if p[-1].dst == a)} for a in repo.sensitive()],
    }
