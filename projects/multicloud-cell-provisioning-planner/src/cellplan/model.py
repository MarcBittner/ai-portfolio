"""Document parsing, flat state paths and the deterministic diff.

A document is: policy, cells (each with its live state), changes (dotted-path overrides per cell) and a rollout.
Desired state is live state with the changes applied. Nothing here calls a model.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

import yaml

MAX_BYTES = 200_000
CLOUDS = {"aws": "EKS", "gcp": "GKE", "azure": "AKS"}
VCPU = {"m5.large": 2, "m5.2xlarge": 8, "m5.4xlarge": 16, "n2-standard-2": 2, "n2-standard-8": 8, "n2-standard-16": 16,
        "Standard_D2s_v5": 2, "Standard_D8s_v5": 8, "Standard_D16s_v5": 16}
DEFAULT_POLICY = {"max_wave_traffic": 30, "max_minor_step": 1}


class PlanError(ValueError):
    pass


@dataclass
class Doc:
    title: str
    policy: dict
    cells: dict[str, dict]
    changes: dict[str, dict]
    waves: list[list[str]] | None

    def as_dict(self) -> dict:
        rollout = {"waves": self.waves} if self.waves is not None else "all-at-once"
        return {"title": self.title, "policy": self.policy, "cells": self.cells, "changes": self.changes, "rollout": rollout}


def _need(cond: bool, msg: str):
    if not cond:
        raise PlanError(msg)


def flatten(state: dict, prefix: str = "") -> dict[str, object]:
    out: dict[str, object] = {}
    for k, v in state.items():
        path = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, path + "."))
        else:
            out[path] = v
    return out


def set_path(state: dict, path: str, value: object) -> None:
    node = state
    parts = path.split(".")
    for p in parts[:-1]:
        node = node.setdefault(p, {})
        _need(isinstance(node, dict), f"change path {path!r} runs through a value")
    node[parts[-1]] = value


def desired_state(cell: dict, changes: dict) -> dict:
    d = copy.deepcopy(cell["live"])
    for path, value in changes.items():
        set_path(d, path, value)
    return d


def minor(version: object) -> int:
    parts = str(version).split(".")
    _need(len(parts) == 2 and all(p.isdigit() for p in parts), f"bad Kubernetes version {version!r}, expected 1.NN")
    return int(parts[0]) * 100 + int(parts[1])


def vcpus(state: dict) -> int:
    total = 0
    for name, pool in state.get("pools", {}).items():
        _need(pool.get("instance") in VCPU, f"pool {name}: unknown instance type {pool.get('instance')!r}")
        _need(isinstance(pool.get("count"), int) and pool["count"] >= 0, f"pool {name}: count must be a whole number")
        total += pool["count"] * VCPU[pool["instance"]]
    return total


def ops(cell: dict, changes: dict) -> list[dict]:
    live = flatten(cell["live"])
    out = []
    for path, to in flatten(desired_state(cell, changes)).items():
        if live.get(path) != to:
            kind = ("upgrade" if path == "k8s_version" else "component" if path.startswith("components.")
                    else "capacity" if path.startswith("pools.") else "scale" if path.startswith("replicas.") else "config")
            out.append({"path": path, "from": live.get(path), "to": to, "kind": kind})
    return out


def parse(text: str) -> Doc:
    if len(text) > MAX_BYTES:
        raise PlanError("document too large")
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise PlanError(f"not valid YAML: {str(exc).splitlines()[0]}") from exc
    _need(isinstance(raw, dict), "document must be a mapping")
    cells = raw.get("cells")
    _need(isinstance(cells, dict) and cells, "cells must be a non-empty mapping")
    for cid, c in cells.items():
        _need(isinstance(c, dict), f"cell {cid}: must be a mapping")
        _need(c.get("cloud") in CLOUDS, f"cell {cid}: cloud must be one of {', '.join(CLOUDS)}")
        _need(c.get("tier") in {"prod", "staging"}, f"cell {cid}: tier must be prod or staging")
        _need(isinstance(c.get("traffic"), int) and 0 <= c["traffic"] <= 100, f"cell {cid}: traffic must be a whole percent")
        _need(isinstance(c.get("live"), dict), f"cell {cid}: live state is required")
        _need(isinstance(c.get("quota_vcpu"), int), f"cell {cid}: quota_vcpu is required")
        minor(c["live"].get("k8s_version"))
        c.setdefault("manual_overrides", [])
        c.setdefault("dr_pair", None)
    for cid, c in cells.items():
        p = c["dr_pair"]
        _need(p is None or (p in cells and cells[p]["dr_pair"] == cid), f"cell {cid}: dr_pair must name a cell that points back")
    changes = raw.get("changes") or {}
    _need(isinstance(changes, dict), "changes must be a mapping of cell to {dotted.path: value}")
    for cid, ch in changes.items():
        _need(cid in cells and isinstance(ch, dict), f"changes: unknown cell {cid!r}")
    policy = {**DEFAULT_POLICY, **(raw.get("policy") or {})}
    _need(all(isinstance(policy[k], int) and policy[k] > 0 for k in DEFAULT_POLICY), "policy values must be positive whole numbers")
    doc = Doc(str(raw.get("title", "change")), policy, cells, {k: dict(v) for k, v in changes.items()}, None)
    rollout = raw.get("rollout", "all-at-once")
    if rollout != "all-at-once":
        _need(isinstance(rollout, dict) and isinstance(rollout.get("waves"), list), "rollout must be all-at-once or {waves: [[cell, ...], ...]}")
        waves = rollout["waves"]
        seen = [c for w in waves for c in w]
        _need(all(isinstance(w, list) for w in waves) and all(c in cells for c in seen), "rollout waves must list known cells")
        _need(len(seen) == len(set(seen)), "a cell appears in more than one wave")
        missing = [c for c in cells if ops(cells[c], doc.changes.get(c, {})) and c not in seen]
        _need(not missing, f"cells with changes but in no wave: {', '.join(missing)}")
        doc.waves = [list(w) for w in waves]
    for cid, c in cells.items():
        vcpus(desired_state(c, doc.changes.get(cid, {})))
    return doc


def changed_cells(doc: Doc) -> list[str]:
    return [cid for cid in doc.cells if ops(doc.cells[cid], doc.changes.get(cid, {}))]


def wave_list(doc: Doc) -> list[list[str]]:
    if doc.waves is not None:
        return [[c for c in w if c in set(changed_cells(doc))] for w in doc.waves if any(c in set(changed_cells(doc)) for c in w)]
    return [changed_cells(doc)] if changed_cells(doc) else []


def dump(obj: object) -> str:
    return yaml.safe_dump(obj, sort_keys=False, default_flow_style=False)
