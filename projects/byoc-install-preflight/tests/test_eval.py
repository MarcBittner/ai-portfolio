from preflight import evaluate as ev
from preflight.scenarios import SCENARIOS, Scenario


def test_eval_passes():
    r = ev.run()
    assert r["passed"] and all(s["match"] for s in r["scenarios"].values())


def test_eval_fails_on_a_wrong_key(monkeypatch):
    monkeypatch.setitem(ev.KEYS, "prepared-account", ["EGRESS"])
    assert not ev.run()["passed"]


def test_eval_fails_when_the_control_gets_a_fault(monkeypatch):
    bad = SCENARIOS["prepared-account"].text.replace("vendor_standing_access: false", "vendor_standing_access: true")
    monkeypatch.setitem(SCENARIOS, "prepared-account", Scenario("prepared-account", "x", "x", bad))
    assert not ev.run()["passed"]
