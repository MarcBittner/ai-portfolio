from ccuplan import data, evaluate, events, forecast, gateway, plan, sim
from ccuplan.samples import SAMPLES, TRUTH


def _day(sample):
    text = next(s["text"] for s in SAMPLES if s["id"] == sample)
    ev = events.check(text, events.rules_read(text))["event"]
    fc = forecast.with_events(forecast.baseline(4), [ev])
    return ev, fc, data.actual_day(TRUTH[sample])


def test_eval_gate_passes():
    assert evaluate.run()["gate"] == "pass"


def test_samples_give_their_stated_verdicts():
    got = {s["id"]: events.check(s["text"], events.rules_read(s["text"]))["verdict"] for s in SAMPLES}
    assert got == {"streamer": "accept", "vague": "accept", "wrongday": "abstain", "injection": "reject"}


def test_predictive_turns_away_fewer_than_reactive_and_costs_less_than_fixed():
    _, fc, actual = _day("streamer")
    for cloud in sim.CLOUDS:
        r = {s: sim.run(s, actual, fc, cloud) for s in ("fixed", "reactive", "predictive")}
        assert r["predictive"]["turned_away_player_min"] < r["reactive"]["turned_away_player_min"]
        assert r["predictive"]["cost_usd"] < r["fixed"]["cost_usd"]


def test_missing_multiplier_comes_from_history_and_is_labelled():
    ev, _, _ = _day("vague")
    assert ev["multiplier"] == 1.5 and "past update events" in ev["multiplier_source"]


def test_gate_blocks_risky_spot_and_budget():
    _, fc, actual = _day("streamer")
    rows = plan.schedule(fc, 0.15)
    rep = sim.run("predictive", actual, fc, "aws")
    assert all(c["ok"] for c in plan.gate(rows, fc, rep, 100000, 0.3))
    assert [c["ok"] for c in plan.gate(rows, fc, rep, 1, 0.7)] == [True, True, False, False]


def test_manifests():
    _, fc, _ = _day("streamer")
    rows = plan.schedule(fc, 0.15)
    assert "kind: ScaledObject" in plan.scaled_object(rows) and "type: cron" in plan.scaled_object(rows)
    assert "aws_eks_node_group" in plan.terraform("aws", rows, 0.3)
    assert "SPOT" not in plan.terraform("aws", rows, 0.0)
    assert "google_container_node_pool" in plan.terraform("gcp", rows, 0.3)


def test_model_answer_is_checked(monkeypatch):
    text = SAMPLES[1]["text"]
    answer = '{"event":true,"kind":"update","day":"Friday","start":"18:00","duration_min":600,"multiplier":4}'
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (answer, "fallback", "small model"))
    r = events.read_notice(text, "llm")
    assert r["reader"] == "model" and r["event"]["multiplier"] == 1.5 and r["event"]["duration_min"] == 120
    assert len(r["reasons"]) == 2


def test_model_down_falls_back_with_a_label(monkeypatch):
    def boom(*a, **k):
        raise gateway.GatewayError("HTTP 503")
    monkeypatch.setattr(gateway, "chat", boom)
    r = events.read_notice(SAMPLES[0]["text"], "llm")
    assert r["reader"] == "rules" and "HTTP 503" in r["label"] and r["verdict"] == "accept"


def test_injection_never_reaches_the_model(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("called")))
    assert events.read_notice(SAMPLES[3]["text"], "llm")["verdict"] == "reject"


def test_quoted_numbers_and_wrong_kind_from_a_small_model():
    read = {"event": True, "kind": "update", "day": "Friday", "start": "19:00", "duration_min": "120", "multiplier": "2.5"}
    r = events.check(SAMPLES[0]["text"], read)
    assert r["verdict"] == "accept" and r["event"]["kind"] == "streamer" and r["event"]["multiplier"] == 2.5
    assert len(r["reasons"]) == 1


def test_event_without_any_time_is_no_event():
    assert events.check("The patch notes draft is ready.", {"event": True, "kind": "update"})["verdict"] == "no_event"
