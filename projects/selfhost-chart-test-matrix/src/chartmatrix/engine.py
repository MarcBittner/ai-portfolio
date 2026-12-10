"""Render, check, merge suggested values, render again: a fix counts only if the second run passes."""

from __future__ import annotations

import copy
from concurrent.futures import ThreadPoolExecutor

import yaml

from . import checks, render
from .profiles import BY_ID, PROFILES

MAX_ROUNDS = 3


def merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, val in over.items():
        out[k] = merge(out[k], val) if isinstance(val, dict) and isinstance(out.get(k), dict) else copy.deepcopy(val)
    return out


class _NoAlias(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


def dump(values: dict) -> str:
    return yaml.dump(values, Dumper=_NoAlias, sort_keys=False) if values else ""


def parse_overrides(text: str) -> dict:
    try:
        if any(isinstance(e, yaml.AliasEvent) for e in yaml.parse(text)):
            raise render.RenderError("YAML aliases are not accepted")
        data = yaml.safe_load(text) or {}
    except yaml.YAMLError as exc:
        raise render.RenderError(f"not valid YAML: {str(exc)[:200]}") from exc
    if not isinstance(data, dict):
        raise render.RenderError("values must be a YAML mapping")
    defaults = render.default_values()
    for key, val in data.items():
        if key not in defaults:
            raise render.RenderError(f"the chart has no value called '{key}'")
        if isinstance(defaults[key], dict) and not isinstance(val, dict):
            raise render.RenderError(f"'{key}' must be a mapping")
    return data


def evaluate_profile(chart: str, profile: dict, overrides: dict) -> dict:
    values = merge(render.default_values(), overrides)
    docs = render.render(chart, values, profile["kube"] + ".0")
    try:
        failures = checks.run_all(docs, profile, values)
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise render.RenderError(f"rendered manifests are malformed: {type(exc).__name__}") from exc
    return {"profile": profile["id"], "objects": len(docs), "failures": failures}


def fix_profile(chart: str, profile: dict) -> dict:
    overrides: dict = {}
    result = evaluate_profile(chart, profile, overrides)
    for _ in range(MAX_ROUNDS):
        fixes = [f["fix"] for f in result["failures"] if f["fix"]]
        if not fixes:
            break
        new = overrides
        for fx in fixes:
            new = merge(new, fx)
        if new == overrides:
            break
        overrides = new
        result = evaluate_profile(chart, profile, overrides)
    return {**result, "overrides": overrides, "overrides_yaml": dump(overrides)}


def _verdict(failures: list[dict]) -> str:
    return "installs" if not failures else "breaks"


def matrix(chart: str = "release", fixed: bool = False) -> dict:
    def one(p: dict) -> dict:
        before = evaluate_profile(chart, p, {})
        r = fix_profile(chart, p) if fixed else before
        workarounds = sorted({f["chart_change"] for f in before["failures"] if f["chart_change"]}) if fixed else []
        failed = {f["check"] for f in r["failures"]}
        return {**p, "objects": r["objects"], "failures": r["failures"], "verdict": _verdict(r["failures"]),
                "cells": {cid: "fail" if cid in failed else "pass" for cid, _ in checks.CHECKS},
                "overrides_yaml": r.get("overrides_yaml", ""), "chart_changes": workarounds}

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(one, PROFILES))
    return {"chart": chart, "fixed": fixed, "checks": [{"id": i, "label": label} for i, label in checks.CHECKS], "profiles": rows,
            "installs": sum(r["verdict"] == "installs" for r in rows), "total": len(rows),
            "failures": sum(len(r["failures"]) for r in rows)}


def pr_diff() -> dict:
    def key(profile_id, f):
        return (profile_id, f["check"], f["object"])

    base = {key(r["id"], f) for r in matrix("release")["profiles"] for f in r["failures"]}
    pr = matrix("pull-request")
    new = [{"profile": r["id"], "profile_name": r["name"], **f}
           for r in pr["profiles"] for f in r["failures"] if key(r["id"], f) not in base]
    template = (render.HERE / "pr" / "templates" / "log-shipper.yaml").read_text()
    return {"new_failures": new, "profiles_hit": sorted({f["profile"] for f in new}), "template": template,
            "verdict": "request changes" if new else "no new breakage"}


def check_custom(profile_id: str, text: str) -> dict:
    p = BY_ID[profile_id]
    r = evaluate_profile("release", p, parse_overrides(text))
    return {**r, "verdict": _verdict(r["failures"])}
