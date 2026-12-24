"""Replay events recorded from a real kube-controller-manager (see tools/record_rollouts.py)."""

import json
from pathlib import Path

import pytest

from rehearsal.controller import ReplicaSet, fenceposts, settle
from rehearsal.manifests import parse, replicas_after_sync

RECORDED = json.loads((Path(__file__).parent / "fixtures" / "controller_trace.json").read_text())


@pytest.mark.parametrize("trace", RECORDED["traces"], ids=lambda t: t["name"])
def test_every_recorded_event_ends_in_the_same_replica_sets(trace):
    start, *steps = trace["steps"]
    desired = start["replicas"]
    surge, _ = fenceposts(trace["maxSurge"], trace["maxUnavailable"], desired)
    sets = {
        "old": ReplicaSet(start["old"]["spec"], start["old"]["available"], desired, desired + surge),
        "new": ReplicaSet(),
    }
    target = "new"
    for number, recorded in enumerate(steps):
        if recorded["event"] == "undo":
            target = "old"
        if recorded["event"].startswith("ready"):
            sets[target].available += 1
        desired = recorded["replicas"]
        surge, unavailable = fenceposts(trace["maxSurge"], trace["maxUnavailable"], desired)
        other = "old" if target == "new" else "new"
        settle(desired, surge, unavailable, sets[other], sets[target])
        for name in ("old", "new"):
            got = {"spec": sets[name].spec, "available": sets[name].available}
            assert got == recorded[name], f"step {number} {recorded['event']}, {name} ReplicaSet"


def test_percentages_round_surge_up_and_unavailable_down():
    assert fenceposts("25%", "25%", 3) == (1, 0)
    assert fenceposts("25%", "25%", 4) == (1, 1)
    assert fenceposts("25%", "25%", 10) == (3, 2)
    assert fenceposts("0%", "25%", 3) == (0, 1)


def bundle(replicas, server_side):
    count = f"replicas: {replicas}" if replicas else ""
    options = "[ServerSideApply=true]" if server_side else "[]"
    return parse(f"""
kind: Deployment
metadata: {{name: probe}}
spec: {{{count}{", " if count else ""}template: {{spec: {{containers: [{{name: c}}]}}}}}}
---
kind: Application
spec: {{syncPolicy: {{syncOptions: {options}}}}}
""")


@pytest.mark.parametrize("trace", RECORDED["traces"], ids=lambda t: t["name"])
def test_replicas_after_the_sync_match_the_api_server(trace):
    before = bundle(trace["git_before"], trace["server_side"])
    after = bundle(trace["git_after"], trace["server_side"])
    assert replicas_after_sync(before, after, trace["live"]) == trace["steps"][1]["replicas"]
