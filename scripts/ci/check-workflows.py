#!/usr/bin/env python3
"""Fail when a workflow would run on a GitHub-hosted runner or expose ours to a fork.

This repository is public and its runners are our own machines, so:
  - every job runs on `[self-hosted, ...]`; a Windows-only job may use windows-latest;
  - workflows start on push, workflow_dispatch, schedule or workflow_call only, because a
    pull request from a fork would run its author's code on our machines;
  - a repeated key is refused: GitHub rejects the whole file, so nothing in it runs;
  - projects-ci.yml keeps its generic jobs: a project's own steps belong in projects/<p>/ci.sh.
"""
import pathlib
import sys

import yaml

TRIGGERS = {"push", "workflow_dispatch", "schedule", "workflow_call"}
WINDOWS = {("auto-underwriting-ci.yml", "framework48"), ("order-erp-ledger-sync-ci.yml", "framework48")}
GENERIC_JOBS = {"plan", "test"}


class Loader(yaml.SafeLoader):
    pass


def mapping(loader, node, deep=False):
    seen = set()
    for key, _ in node.value:
        k = loader.construct_object(key, deep=True)
        if k in seen:
            raise yaml.YAMLError(f"duplicate key '{k}' at line {key.start_mark.line + 1}")
        seen.add(k)
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)


def problems(name, text):
    try:
        doc = yaml.load(text, Loader)
    except yaml.YAMLError as e:
        return [f"{name}: GitHub will reject this file: {e}"]
    out = []
    on = doc.get("on", doc.get(True))  # YAML 1.1 reads a bare `on` as true
    events = {on} if isinstance(on, str) else set(on or [])
    for e in sorted(events - TRIGGERS):
        out.append(f"{name}: trigger '{e}' can run a fork's code on our runners; allowed: {', '.join(sorted(TRIGGERS))}")
    for job, spec in (doc.get("jobs") or {}).items():
        if "uses" in spec and "runs-on" not in spec:
            continue
        labels = spec.get("runs-on")
        if isinstance(labels, dict):
            labels = labels.get("labels")
        labels = [labels] if isinstance(labels, str) else labels or []
        if "self-hosted" in labels:
            continue
        if labels == ["windows-latest"] and (name, job) in WINDOWS:
            continue
        out.append(f"{name}: job '{job}' runs on {labels}; use [self-hosted, paradox]")
    if name == "projects-ci.yml":
        for job in sorted(set(doc.get("jobs") or {}) - GENERIC_JOBS):
            out.append(f"{name}: job '{job}' is project-specific; put its steps in projects/<p>/ci.sh")
    return out


def main():
    found = []
    d = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows")
    files = sorted([*d.glob("*.yml"), *d.glob("*.yaml")])
    for f in files:
        found += problems(f.name, f.read_text(encoding="utf-8"))
    for p in found:
        print(f"::error::{p}")
    print(f"{len(files)} workflows, {len(found)} problems")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
