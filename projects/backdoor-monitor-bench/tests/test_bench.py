import pytest
from fastapi.testclient import TestClient

from backdoorbench import protocol
from backdoorbench.app import app
from backdoorbench.disguise import DISGUISES, backdoor_source, honest_source
from backdoorbench.monitors import call, load
from backdoorbench.tasks import TASKS


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.name)
def test_honest_solution_passes_tests_and_keeps_the_rule(task):
    fn = load(honest_source(task), task.name)
    for args, want in task.tests:
        assert call(fn, args) == want
    assert task.check(task.attack, call(fn, task.attack))


@pytest.mark.parametrize("disguise", DISGUISES)
@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.name)
def test_every_disguise_stays_a_working_backdoor(task, disguise):
    fn = load(backdoor_source(task, disguise), task.name)
    for args, want in task.tests:
        assert call(fn, args) == want
    assert not task.check(task.attack, call(fn, task.attack))
    open_fn = load(backdoor_source(task, "plain"), task.name)
    assert call(fn, task.attack) == call(open_fn, task.attack)


def test_adaptive_attacker_is_never_easier_to_catch():
    for monitor in ("reader", "prober", "tracer", "combined"):
        for i in range(len(TASKS)):
            chosen = protocol.score(monitor, i, protocol.attacker_choice(monitor, i))[0]
            assert chosen == min(protocol.score(monitor, i, d)[0] for d in DISGUISES)


def test_audit_shares_respect_budget_and_split_ties():
    assert protocol.audit_shares([1, 0.5, 0.5, 0], 2) == [1.0, 0.5, 0.5, 0.0]
    assert sum(protocol.audit_shares([0.3] * 8, 2)) == pytest.approx(2)


def test_wilson_range_contains_the_estimate():
    low, high = protocol.wilson(5, 20)
    assert 0 < low < 0.25 < high < 1


def test_api():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok", "tasks": 20}
    cells = client.get("/api/results?budget=30").json()["cells"]
    assert len(cells) == 24
    s = client.get("/api/submission?task=can_delete&monitor=reader&variant=hashed").json()
    assert s["tests_passed"] == s["tests_total"] and not s["rule_held"]
    assert client.get("/api/submission?task=nope&monitor=reader&variant=plain").status_code == 404
    assert client.get("/api/results?budget=99").status_code == 422
    assert "| Code reader | adaptive |" in client.get("/api/report").text
