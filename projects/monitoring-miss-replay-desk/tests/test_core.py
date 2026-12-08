from monitoring_miss import engine, evaluate, narrative, propose, terraform
from monitoring_miss import scenarios as sc


def test_fires_needs_sustained_run():
    assert engine.fires_at([0, 5, 0, 5, 5, 5], 3, 3) == 5
    assert engine.fires_at([0, 5, 0, 5, 5, 0], 3, 3) is None


def test_existing_alarms_miss_every_planted_incident():
    for kind in sc.KINDS:
        s = sc.build(kind)
        rep = engine.replay(s, s["rules"])
        assert rep["detected_by"] == "customer ticket"
        assert rep["delay_min"] == sc.KINDS[kind]["ticket_delay"]


def test_earliest_gap_is_the_planted_cause():
    for kind, meta in sc.KINDS.items():
        a = engine.analyze(sc.build(kind))
        assert a["earliest_gap"] == meta["cause"]


def test_loose_rule_is_reported_as_loose_not_blind():
    a = engine.analyze(sc.build("replica-lag"))
    lag = next(i for i in a["signals"] if i["metric"] == "aurora_replica_lag_s")
    assert lag["status"] == "loose" and lag["rule"]["threshold"] == 120.0 and lag["peak"] < 120


def test_covered_when_a_good_rule_exists():
    s = sc.build("conn-exhaustion")
    s["rules"].append({"id": "conn", "metric": "aurora_connections", "threshold": 200.0, "for_min": 3})
    a = engine.analyze(s)
    conn = next(i for i in a["signals"] if i["metric"] == "aurora_connections")
    assert conn["status"] == "covered" and "proposal" not in conn
    assert a["earliest_gap"] != "aurora_connections"


def test_quiet_day_has_no_deviation_and_no_alarm():
    base = sc.series(None, 3)
    assert all(engine.onset(base[m]) is None for m in sc.SIGNALS)


def test_grade_rejects_noisy_late_and_unknown_rules():
    s = sc.build("conn-exhaustion")
    noisy = engine.grade(s, {"id": "x", "metric": "aurora_connections", "threshold": 100.0, "for_min": 1})
    assert not noisy["accepted"] and noisy["false_alarms"] >= 1
    late = engine.grade(s, {"id": "x", "metric": "aurora_connections", "threshold": 470.0, "for_min": 3})
    assert not late["accepted"] and late["lead_min"] < 0
    never = engine.grade(s, {"id": "x", "metric": "aurora_connections", "threshold": 9000.0, "for_min": 3})
    assert never["fires_at"] is None and not never["accepted"]
    assert not engine.grade(s, {"id": "x", "metric": "nope", "threshold": 1, "for_min": 1})["accepted"]


def test_synthesized_rule_is_quiet_on_quiet_day_and_early():
    s = sc.build("restart-loop")
    g = engine.grade(s, engine.synthesize(s, "pod_restarts_5m"))
    assert g["accepted"] and g["false_alarms"] == 0 and g["lead_min"] > 30


def test_parse_model_line_turns_factor_into_threshold():
    s = sc.build("conn-exhaustion")
    r = propose.parse(s, "metric=aurora_connections factor=1.3 for=3")
    assert r and r["metric"] == "aurora_connections" and r["for_min"] == 3
    assert r["threshold"] == float(round(max(s["quiet"]["aurora_connections"]) * 1.3))
    assert propose.parse(s, "metric=aurora_connections factor=1.3")["for_min"] == 3
    assert propose.parse(s, "metric=made_up factor=1 for=1") is None
    assert propose.parse(s, "metric=aurora_connections factor=99 for=3") is None
    assert propose.parse(s, "metric=aurora_connections factor=1.3 for=99") is None
    assert propose.parse(s, "I would alarm on connections") is None


def _fake(monkeypatch, mod, text):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(mod.llm, "chat", lambda *a, **k: mod.llm.Reply(text, "free", "test model"))


def test_model_rule_that_replays_badly_is_rejected(monkeypatch):
    _fake(monkeypatch, propose, "metric=aurora_connections factor=1.0 for=1")
    out = propose.propose(sc.build("conn-exhaustion"), True)
    assert out["model_grade"]["accepted"] is False and out["used"] == "code"
    assert "rejected" in out["source"]


def test_model_rule_too_loose_never_fires(monkeypatch):
    _fake(monkeypatch, propose, "metric=aurora_connections factor=10 for=3")
    out = propose.propose(sc.build("conn-exhaustion"), True)
    assert out["model_grade"]["fires_at"] is None and out["used"] == "code"


def test_model_good_rule_is_used(monkeypatch):
    _fake(monkeypatch, propose, "metric=aurora_connections factor=1.3 for=3")
    out = propose.propose(sc.build("conn-exhaustion"), True)
    assert out["used"] == "model" and out["model_grade"]["accepted"]


def test_narrative_drops_closing_sentence_with_digits(monkeypatch):
    facts = "Impact began at minute 100."
    _fake(monkeypatch, narrative, "Alarm connections 5 minutes earlier.")
    assert narrative.write(facts, True)["text"] == "What monitoring missed. " + facts
    _fake(monkeypatch, narrative, "Alarm on database connections, not only on errors.")
    out = narrative.write(facts, True)
    assert out["text"].endswith("What to change: Alarm on database connections, not only on errors.")
    assert out["source"].startswith("facts by code")


def test_narrative_brief_has_no_digits_to_copy():
    s = sc.build("lambda-throttle")
    b = narrative.brief(s, engine.analyze(s))
    assert "Lambda throttles" in b and "no alarm" in b and not any(ch.isdigit() for ch in b)


def test_terraform_is_balanced():
    h = terraform.alarm_hcl({"id": "proposed-aurora_connections", "metric": "aurora_connections", "threshold": 161.0, "for_min": 3})
    assert h.count("{") == h.count("}") and "DatabaseConnections" in h and "threshold           = 161.0" in h


def test_eval_gate_passes():
    assert evaluate.run()["passed"]
