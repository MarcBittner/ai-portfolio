from __future__ import annotations

import copy
import re
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine, fixes, render
from .fleet import clusters

app = FastAPI(title="silent-alert-finder")
FLEET = clusters()
BY_NAME = {c.name: c for c in FLEET}
RULES = engine.load_rules()
BASE = engine.load_layers()


class ExtraDrop(BaseModel):
    layer: str = Field(max_length=60)
    regex: str = Field(min_length=1, max_length=80)


class Change(BaseModel):
    fixes: list[str] = Field(default_factory=list, max_length=20)
    drop: ExtraDrop | None = None


def layer_names() -> list[str]:
    names = ["global"]
    for level in engine.LAYER_ORDER[1:]:
        keys = sorted({getattr(c, "name" if level == "cluster" else level) for c in FLEET})
        names += [f"{level}.{k}" for k in keys]
    return names


# User regexes run against a handful of known metric names; nested quantifiers are refused to rule out backtracking.
RISKY = re.compile(r"[*+}]\s*\)\s*[*+{]|\(\?|\\\d")


def layers_for(change: Change) -> dict:
    try:
        layers = fixes.apply(BASE, RULES, change.fixes)
    except (KeyError, ValueError):
        raise HTTPException(422, "that fix does not apply to the current config") from None
    if change.drop:
        if change.drop.layer not in layer_names():
            raise HTTPException(422, "unknown layer")
        if RISKY.search(change.drop.regex) or len(re.findall(r"[*+{]", change.drop.regex)) > 3:
            raise HTTPException(422, "use a simple metric name pattern, for example kube_pod_.*")
        try:
            re.compile(change.drop.regex)
        except re.error as err:
            raise HTTPException(422, f"not a valid regex: {err}") from None
        layers = _with_drop(layers, change.drop)
    return layers


def _with_drop(layers: dict, drop: ExtraDrop) -> dict:
    layers = copy.deepcopy(layers)
    fixes.set_path(layers, drop.layer).setdefault("drop", {})["proposed"] = drop.regex
    return layers


@app.get("/health")
def health() -> dict:
    return {"ok": True, "clusters": len(FLEET)}


@app.get("/api/meta")
def meta() -> dict:
    return {"clusters": [asdict(c) for c in FLEET], "rules": RULES["rules"], "layers": layer_names()}


@app.post("/api/evaluate")
def evaluate(change: Change) -> dict:
    layers = layers_for(change)
    results = engine.evaluate(layers, FLEET, RULES)
    out = {
        "total": len(results),
        "blind": sum(not r["ok"] for r in results),
        "blind_clusters": len({r["cluster"] for r in results if not r["ok"]}),
        "cells": {f"{r['cluster']}|{r['rule']}": r["cause"] for r in results if not r["ok"]},
        "fixes": fixes.proposals(layers, FLEET, RULES),
    }
    if change.drop:
        before = engine.evaluate(layers_for(Change(fixes=change.fixes)), FLEET, RULES)
        seen = {(r["cluster"], r["rule"]) for r in before if not r["ok"]}
        out["newly_blind"] = sorted(
            f"{r['cluster']}|{r['rule']}" for r in results if not r["ok"] and (r["cluster"], r["rule"]) not in seen
        )
    return out


@app.post("/api/trace/{cluster}/{rule}")
def trace(cluster: str, rule: str, change: Change) -> dict:
    found = next((r for r in RULES["rules"] if r["name"] == rule), None)
    if cluster not in BY_NAME or found is None:
        raise HTTPException(404, "unknown cluster or alert")
    layers = layers_for(change)
    c = BY_NAME[cluster]
    result = engine.trace(engine.effective(layers, c), found, c, RULES["tenant"])
    return {**result, "expr": found["expr"], "collector": render.collector_config(layers, c)}


@app.get("/api/rules.tf")
def rules_tf() -> dict:
    return {"text": render.rule_terraform(RULES, list(BY_NAME))}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")
