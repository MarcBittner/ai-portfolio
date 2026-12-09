from riskmap import evaluate as ev


def test_eval_passes_and_every_scenario_matches_its_key():
    r = ev.run()
    assert r["passed"], r["metrics"]
    assert all(s["match"] for s in r["scenarios"].values())


def test_eval_fails_when_a_key_is_wrong(monkeypatch):
    monkeypatch.setitem(ev.KEYS, "ticket-summarizer", ["AGT01:summary_writer"])
    r = ev.run()
    assert not r["passed"] and not r["scenarios"]["ticket-summarizer"]["match"]


def test_eval_fails_when_the_control_gets_a_fault(monkeypatch):
    from riskmap import agents
    from riskmap.scenarios import SCENARIOS, Scenario
    bad = SCENARIOS["ticket-summarizer"].text.replace("approval: required", "approval: none")
    monkeypatch.setitem(SCENARIOS, "ticket-summarizer", Scenario("ticket-summarizer", "x", "x", bad))
    assert agents.review(bad)["findings"]
    assert not ev.run()["passed"]
