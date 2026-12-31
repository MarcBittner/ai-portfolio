from dataclasses import replace

from gate.engine import prove
from gate.incidents import CANDIDATES, SUITE


def test_every_check_in_the_suite_fails_where_caused_and_passes_where_repaired(history):
    for incident in SUITE:
        proof = prove(history, incident)
        assert (proof["broke"]["status"], proof["fixed"]["status"]) == ("failed", "passed"), incident.key
        assert proof["counts"]


def test_a_check_that_would_not_have_caught_the_incident_is_thrown_out(history):
    proof = prove(history, CANDIDATES[0])
    assert not proof["counts"]
    assert "also passes on the commit that caused" in proof["reason"]


def test_a_check_that_fails_after_the_repair_is_thrown_out(history, monkeypatch):
    broke, _ = history.trees["retry"]
    monkeypatch.setitem(history.trees, "retry", (broke, broke))
    proof = prove(history, next(i for i in SUITE if i.tag == "retry"))
    assert not proof["counts"]
    assert "does not pass on the commit that repaired" in proof["reason"]


def test_a_check_that_cannot_run_proves_nothing(history):
    proof = prove(history, replace(SUITE[0], check="no_such_check"))
    assert not proof["counts"]
    assert "could not run" in proof["reason"]


def test_the_history_holds_thirteen_commits(history):
    assert history.length == 13
