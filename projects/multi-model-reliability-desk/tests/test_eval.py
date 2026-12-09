from reliab import evaluate as ev
from reliab.scenarios import SCENARIOS, Scenario


def test_eval_passes():
    r = ev.run()
    assert r["passed"] and all(s["match"] for s in r["scenarios"].values())


def test_eval_fails_on_a_wrong_key(monkeypatch):
    monkeypatch.setitem(ev.KEYS, "healthy-service", ["BURN_PAGE"])
    assert not ev.run()["passed"]


def test_eval_fails_when_the_control_gets_a_fault(monkeypatch):
    bad = SCENARIOS["healthy-service"].text.replace("family: vendor-b", "family: vendor-a")
    monkeypatch.setitem(SCENARIOS, "healthy-service", Scenario("healthy-service", "x", "x", bad))
    assert not ev.run()["passed"]
