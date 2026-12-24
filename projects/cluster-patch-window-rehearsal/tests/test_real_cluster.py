"""The simulator against what `kubectl drain` did on a real control plane (tools/real_cluster.py)."""

import json
import re
from pathlib import Path

import pytest
import yaml
from build import app, budget, node

from patchwindow.advise import Request, rehearse
from patchwindow.cluster import Site, read_dump
from patchwindow.drain import Settings, Sim
from patchwindow.sample import sample_objects, sample_request

HERE = Path(__file__).parent
REAL = json.loads((HERE / "recorded/drains.json").read_text())
SAMPLE = (HERE.parent / "src/patchwindow/sample.yaml").read_text()
REPAIRS = [{"op": "repair", "pod": "scada/historian-db-2"}, {"op": "scale", "id": "scada/iccp-link", "to": 2},
           {"op": "scale", "id": "adms/training-simulator", "to": 0}]


def tags(step):
    names = [p for x in step.problems if x["kind"] == "budget" for p in x["pods"]]
    return sorted(re.sub(r"-[a-z0-9]+-[a-z0-9]{5}$", "", n) for n in names)


def refused(real):
    """The pods that were still refused when the drain gave up. Whether kubectl also prints a refusal that
    clears on the next try depends on how fast the replacement got Ready in that run."""
    found = {f"{ns}/{name}" for line in real["output"]
             for name, ns in re.findall(r'evicting pods/"([^"]+)" -n "([^"]+)": global timeout', line)}
    return sorted(re.sub(r"-[a-z0-9]+-[a-z0-9]{5}$", "", n) for n in found)


def compare(sim, real, **kw):
    budgets = {k: list(v) for k, v in sim.budget_status().items()}
    assert budgets == real["budgets"], real["node"]
    step = sim.step(real["node"], **kw)
    assert tags(step) == refused(real), real["node"]
    return step


@pytest.mark.parametrize("scenario,ops", [("as_is", []), ("repaired", REPAIRS)])
def test_every_drain_ends_the_way_kubectl_ended(scenario, ops):
    sim = Sim(Site(read_dump(SAMPLE)), Settings())
    sim.apply(ops)
    for real in REAL[scenario]:
        step = compare(sim, real)
        assert (step.state in ("patched", "down")) == (real["exit"] == 0), real["node"]


def test_after_a_lost_node_the_next_worker_is_refused():
    sim = Sim(Site(read_dump(SAMPLE)), Settings())
    sim.apply(REPAIRS)
    first, second = REAL["node_lost"]
    compare(sim, first, lost_at=3600)
    assert compare(sim, second).state == "blocked"


def test_pending_message_is_the_schedulers_own():
    sim = Sim(Site(read_dump(SAMPLE)), Settings())
    for real in REAL["as_is"]:
        step = sim.step(real["node"])
        if real["node"] == "cmp-1":
            [flow] = [p for p in step.problems if p["object"] == "adms/power-flow"]
            assert real["pending"]["adms/power-flow"].startswith(flow["message"] + " preemption")


@pytest.mark.parametrize("replicas,key,value,want", REAL["edges"]["rules"])
def test_budget_arithmetic(replicas, key, value, want):
    sim = Sim(Site([node("a"), *app("x", ["a"] * replicas), budget("x", **{key: value})]), Settings())
    assert list(sim.budget_status()["ops/x"]) == want


def test_two_budgets_on_one_pod_fail_the_drain():
    assert any("more than one PodDisruptionBudget" in line for line in REAL["edges"]["two_budgets"]["output"])
    second = budget("x", maxUnavailable=1)
    second["metadata"]["name"] = "x-too"
    sim = Sim(Site([node("a"), node("b"), *app("x", ["a", "b"]), budget("x", maxUnavailable=1), second]), Settings())
    step = sim.step("a")
    assert step.state == "blocked" and step.problems[0]["kind"] == "two_budgets"


def test_the_runbook_ran_on_the_real_cluster_word_for_word():
    recorded = REAL["runbook"]
    now = rehearse(sample_objects(), Request(**sample_request(), ops=recorded["ops"]))
    assert now["verdict"]["level"] == "go"
    commands = [line for line in now["runbook"].splitlines() if line.startswith("kubectl")]
    assert commands == [c["command"] for c in recorded["commands"]]
    assert [c for c in recorded["commands"] if c["exit"]] == []
    assert recorded["budgets_after"]["scada/iccp-link"] == [1, 1, 1, 0]  # the budget is back as it was


def test_sample_is_the_export_of_that_cluster():
    kinds = {o["kind"] for o in yaml.safe_load(SAMPLE)["items"]}
    assert {"Node", "Pod", "PodDisruptionBudget", "PersistentVolume", "Deployment", "ReplicaSet"} <= kinds
