from fastapi.testclient import TestClient

from pilotdesk import case, draft, pilot, signals
from pilotdesk.api import app


def test_envelope_analysis_finds_the_planted_defect():
    healthy = signals.features(signals.snapshot((9, 1), "", 0.0, 0.2, 0.0))
    outer = signals.features(signals.snapshot((9, 1), "outer", 0.8, 0.2, 0.0))
    inner = signals.features(signals.snapshot((9, 1), "inner", 0.8, 0.2, 0.0))
    assert outer[0] > healthy[0] + 1 and outer[0] > outer[1]
    assert inner[1] > healthy[1] + 0.7 and inner[1] > inner[0]


def test_data_checks_catch_clipping_and_dropout():
    assert signals.data_problem(signals.snapshot((9, 2), "", 0, 0.2, 0)) == ""
    assert "clipped" in signals.data_problem(signals.snapshot((9, 2), "", 0, 0.2, 0, "clipped"))
    assert "dropout" in signals.data_problem(signals.snapshot((9, 2), "", 0, 0.2, 0, "dropout"))


def test_default_pilot_passes_and_beats_the_vibration_alarm():
    r = pilot.results(0.5)
    d, today = r["detector"], r["today"]
    assert len(d["caught"]) >= 6 and len(d["false_alarms"]) <= 2
    assert len(d["caught"]) > len(today["caught"])
    assert case.assess(case.Terms())["verdict"] == "Propose the production contract"


def test_alert_needs_two_readings_in_a_row():
    assert pilot.first_alert([(1, True), (2, False), (3, True), (4, True)]) == 4
    assert pilot.first_alert([(1, True), (2, False), (3, True)]) is None


def test_stricter_exit_criteria_and_low_price_change_the_verdict():
    assert case.assess(case.Terms(min_lead_weeks=16))["verdict"] == "Extend the pilot"
    assert case.assess(case.Terms(price_per_motor_year=2000))["verdict"] == "Reprice before proposing"


def test_model_step_with_numbers_results_or_the_wrong_step_is_dropped():
    terms = case.Terms(min_lead_weeks=16)
    bad = ("We should extend the pilot, since all criteria were met except the warning time for your crews.",
           "Extending the pilot for 8 more weeks will give your maintenance crews a clearer picture of faults.",
           "Sign the contract now and continue learning with your maintenance crews as the alerts arrive.")
    for text in bad:
        out = draft.readout(terms, chat=lambda *a, text=text: (text, "stub"))
        assert out["written_by"] == "Template (no model)", text
        assert "missed: median warning" in out["results"]


def test_model_step_that_matches_the_decision_is_kept():
    text = "We suggest a production contract so your crews can plan bearing work before a motor fails in service."
    out = draft.readout(case.Terms(), chat=lambda *a: (text, "stub"))
    assert out["written_by"] == "stub" and out["next_step"] == text


def test_routes():
    with TestClient(app) as c:
        assert c.get("/health").json() == {"status": "ok"}
        assert "pilot" in c.get("/").text
        assert c.get("/api/signal?motor=2&week=13").json()["score"] > 0.5
        assert c.post("/api/case", json={}).json()["criteria"][0]["met"]
        assert c.post("/api/case", json={"planned_cost": 99999}).status_code == 422
        assert c.post("/api/readout", json={}).json()["next_step"]
