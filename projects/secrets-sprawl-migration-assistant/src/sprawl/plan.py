"""Import manifest, file patches and rotation order. The manifest never carries a value, only fingerprints."""
from __future__ import annotations

import base64
import heapq
from typing import Any

from .classify import build_groups
from .data import ENVS
from .scan import Finding, scan_customer

REF = "${secret:%s}"


def embeds(groups: list[dict[str, Any]]) -> dict[str, str]:
    """connection string path -> the standalone password it embeds (same value)."""
    by_fp = {fp: g for g in groups if g["kind"] == "password" for fp in (e["fp"] for e in g["envs"].values())}
    out = {}
    for g in groups:
        if g["kind"] == "db_url":
            for e in g["envs"].values():
                src = by_fp.get(e["fp"])
                if src and src["path"] != g["path"]:
                    out[g["path"]] = src["path"]
    return out


def rotation_order(groups: list[dict[str, Any]]) -> dict[str, Any]:
    nodes = {g["path"]: g for g in groups if g["rotation"] != "none"}
    emb = embeds(groups)
    after: dict[str, set[str]] = {p: set() for p in nodes}
    why: dict[str, list[str]] = {p: [] for p in nodes}
    for url, pw in emb.items():
        if url in nodes and pw in nodes:
            after[url].add(pw)
            why[url].append(f"embeds the password of {pw}: rotate that first, then update this connection string")
    deploy = [p for p, g in nodes.items() if g["deploy_credential"]]
    for d in deploy:
        for p in nodes:
            if p != d and p not in deploy:
                after[d].add(p)
        why[d].append("used by the deploy pipeline: rotated last so the pipeline can still roll out every other change")
    indeg = {p: len(a) for p, a in after.items()}
    rdeps: dict[str, list[str]] = {p: [] for p in nodes}
    for p, a in after.items():
        for q in a:
            rdeps[q].append(p)
    heap = [(-nodes[p]["score"], p) for p, n in indeg.items() if n == 0]
    heapq.heapify(heap)
    order: list[dict[str, Any]] = []
    while heap:
        _, p = heapq.heappop(heap)
        g = nodes[p]
        order.append({"n": len(order) + 1, "path": p, "team": g["team"], "level": g["level"], "rotation": g["rotation"],
                      "why": why[p] or [f"highest remaining risk ({g['level']}, score {g['score']})"]})
        for r in rdeps[p]:
            indeg[r] -= 1
            if indeg[r] == 0:
                heapq.heappush(heap, (-nodes[r]["score"], r))
    cyclic = [p for p, n in indeg.items() if n > 0]
    return {"order": order, "cyclic": cyclic}


def manifest(groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    emb = embeds(groups)
    out = []
    for g in groups:
        out.append({"path": g["path"], "team": g["team"], "key": g["key"], "kind": g["kind"],
                    "environments": {e: g["envs"][e]["fp"] for e in ENVS if e in g["envs"]},
                    "action": "import" if g["import"] else "revoke (history only)",
                    "level": g["level"], "rotation": g["rotation"], "deploy_credential": g["deploy_credential"],
                    "embeds": emb.get(g["path"]),
                    "sources": [f"{s['file']}:{s['line']}" for s in g["sources"]]})
    return out


def _team_key(groups: list[dict[str, Any]]) -> dict[str, str]:
    return {s["id"]: g["path"] for g in groups for s in g["sources"]}


def patches(c: dict[str, Any], groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ref = _team_key(groups)
    return [{"file": f.file, "line": f.line, "key": f.key, "before": f.masked, "after": REF % ref[f.id]}
            for f in scan_customer(c)["repo"] if f.tracked]


def apply_patches(files: dict[str, str], todo: list[Finding], repl: dict[tuple[str, int], str]) -> dict[str, str]:
    new = dict(files)
    for f in todo:
        if (f.file, f.line) not in repl:
            continue
        lines = new[f.file].splitlines(keepends=True)
        raw = lines[f.line - 1]
        token = base64.b64encode(f.value.encode()).decode() if f.source.startswith("k8s") else f.value
        lines[f.line - 1] = raw.replace(token, repl[(f.file, f.line)])
        new[f.file] = "".join(lines)
    return new


def build_plan(c: dict[str, Any]) -> dict[str, Any]:
    groups = build_groups(c)
    rot = rotation_order(groups)
    pat = patches(c, groups)
    teams: dict[str, list[str]] = {}
    for step in rot["order"]:
        teams.setdefault(step["team"], []).append(step["path"])
    return {"groups": groups, "manifest": manifest(groups), "patches": pat, "rotation": rot["order"],
            "cyclic": rot["cyclic"], "by_team": teams}
