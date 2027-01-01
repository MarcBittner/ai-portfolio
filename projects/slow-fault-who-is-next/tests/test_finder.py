"""The rule: which change, if any, is behind the failures."""

import ast
import dataclasses
from pathlib import Path

import numpy as np
import pytest

from slowfault import finder, methods, report, sim
from slowfault.model import BadEvent, check_event
from slowfault.scenarios import random_week, week_one, week_two

SRC = Path(__file__).parents[1] / "src" / "slowfault"


@pytest.fixture(scope="module")
def one():
    return report.run(1)


@pytest.fixture(scope="module")
def two():
    return report.run(2)


def test_week_one_names_the_old_host_update(one):
    _, _, _, found, _ = one
    assert (found.verdict, found.causes, found.measure) == ("one", ["hostsw-1208"], "tracked")
    assert len(found.failed) == 3
    assert report.headline(one[2], found, one[4]).startswith("One fault, not 3: the host software update")


def test_the_last_change_before_each_failure_is_innocent_and_not_named(one):
    found = one[3]
    last = {c.change for c in found.last_change.values()}
    assert len(last) == 3
    assert all(c.by == "customer" for c in found.last_change.values())
    assert not last & set(found.causes)
    assert methods.last_change(found) is None


def test_a_change_that_reached_everyone_explains_nothing(one):
    found = one[3]
    wide = next(c for c in found.candidates if c.change == "netrules-1202")
    assert wide.got_before == 3 and not wide.comparable and not wide.passed


def test_week_two_finds_three_separate_faults_and_lists_nobody(two):
    _, _, _, found, ahead = two
    assert found.verdict == "separate" and ahead == []
    result = report.result(2, "quiet")
    assert result["sentence"].startswith("3 separate faults")
    assert "rows" not in result and len(result["against"]) == 3


def test_two_changes_in_the_same_waves_cannot_be_told_apart():
    s = week_one()
    update = next(r for r in s.rollouts if r.change == "hostsw-1208")
    s.rollouts.append(sim.Rollout("driver-1208", "Network driver update", "service team", dict(update.when)))
    obs = sim.observe(sim.simulate(s))
    found = finder.find(obs)
    assert found.verdict == "cannot_tell"
    assert sorted(found.causes) == ["driver-1208", "hostsw-1208"]
    assert "cannot tell them apart" in report.headline(obs, found, [])


def test_the_answer_does_not_depend_on_names_or_order(one):
    obs, found = one[2], one[3]
    order = np.random.default_rng(1).permutation(len(obs.customers))
    rename = {c: f"z{99 - n:02d}" for n, c in enumerate(obs.customers)}
    events = [{**e, "subject": rename[e["subject"]]} for e in reversed(obs.events)]
    mixed = dataclasses.replace(
        obs, customers=[rename[obs.customers[i]] for i in order], names={rename[c]: "x" for c in obs.customers},
        values=obs.values[order], events=events,
        tickets=[dataclasses.replace(t, customer=rename[t.customer]) for t in reversed(obs.tickets)])
    again = finder.find(mixed)
    assert (again.verdict, again.causes, again.measure) == (found.verdict, found.causes, found.measure)
    p = {(c.change, x.measure): x.p_holm for c in found.candidates for x in c.looks}
    assert p == {(c.change, x.measure): pytest.approx(x.p_holm) for c in again.candidates for x in c.looks}


def test_the_finder_cannot_read_the_simulation():
    for name in ("finder.py", "forecast.py", "repair.py", "model.py", "methods.py"):
        for node in ast.walk(ast.parse((SRC / name).read_text())):
            if isinstance(node, ast.ImportFrom | ast.Import):
                imported = [getattr(node, "module", None) or "", *[a.name for a in node.names]]
                assert not any(part in ("sim", "scenarios") for item in imported for part in item.split(".")), name
    assert not {f.name for f in dataclasses.fields(sim.observe(sim.simulate(week_two())))} & {"effects", "hosts"}


def test_a_change_event_needs_the_required_cloudevents_fields(one):
    event = one[2].events[0]
    assert check_event(event) is event
    for field in ("specversion", "id", "source", "type"):
        with pytest.raises(BadEvent):
            check_event({k: v for k, v in event.items() if k != field})
    with pytest.raises(BadEvent):
        check_event({**event, "specversion": "0.3"})


@pytest.mark.parametrize("kind", ["slow", "sudden", "separate", "twins"])
def test_one_unseen_kind_of_week_each(kind):
    scenario, truth = random_week(kind, 123)
    found = finder.find(sim.observe(sim.simulate(scenario)))
    expected = {"slow": ("one", [truth]), "sudden": ("one", [truth]), "separate": ("separate", []),
                "twins": ("cannot_tell", ["update-x", "update-y"])}[kind]
    assert (found.verdict, sorted(found.causes)) == expected


def test_a_change_one_failed_customer_never_got_is_not_named(one):
    obs = one[2]
    events = [e for e in obs.events if (e["data"]["change"], e["subject"]) != ("hostsw-1208", "c00")]
    assert finder.find(dataclasses.replace(obs, events=events)).verdict == "separate"


def test_a_measure_that_did_not_reach_its_limit_at_every_failure_is_not_named(one):
    obs = one[2]
    values = obs.values.copy()
    values[obs.row("c00"), finder.KEYS.index("tracked")] *= 0.9
    assert finder.find(dataclasses.replace(obs, values=values)).verdict == "separate"
