"""Each case was planned by the real Terraform binary (tools/record_moves.py). The answers must match."""

import json
from pathlib import Path

import pytest
from scenarios import scenarios

from modulegate.plan import Module, Root, plan, read_state

CASES = json.loads((Path(__file__).parent / "golden/moves.json").read_text())["cases"]
ACTIONS = {"no-op": ["no-op"], "update": ["update"], "replace": ["delete", "create"], "delete": ["delete"],
           "create": ["create"], "forget": ["forget"]}


@pytest.mark.parametrize("name", CASES)
def test_same_plan_as_terraform(name):
    case = CASES[name]
    root = Root(case["call"])
    got = plan(Module({"main.tf": case["candidate"]}), Module({"main.tf": case["current"]}), root,
               read_state(json.dumps(case["state"]), root.name))
    assert got.unknown == []
    assert [e.title for e in got.errors] == case["expected"]["errors"]
    changes = {}
    for c in got.changes:
        entry = {"actions": ACTIONS[c.action]}
        if c.was:
            entry["was"] = f"module.{root.name}.{c.was}"
        changes[f"module.{root.name}.{c.address}"] = entry
    assert changes == case["expected"]["changes"]


PLANS = json.loads((Path(__file__).parent / "golden/sample.json").read_text())["plans"]


@pytest.mark.parametrize("job", list(scenarios()), ids=lambda j: f"{j[0]}-{j[1]}")
def test_same_plan_as_the_aws_provider(job):
    scenario, name, files, previous, call, state = job
    got = plan(Module(files), Module(previous), Root(call), state)
    assert got.unknown == [] and got.errors == []
    changes = {}
    for c in got.changes:
        entry = {"actions": ACTIONS[c.action]}
        if c.was:
            entry["was"] = f"module.db.{c.was}"
        if forced := sorted(a.name for a in c.attrs if a.effect == "replace"):
            entry["forced_by"] = forced
        changes[f"module.db.{c.address}"] = entry
    assert changes == PLANS[scenario][name]
