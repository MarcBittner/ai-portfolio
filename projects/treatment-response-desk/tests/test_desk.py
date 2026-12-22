import numpy as np
import pytest
from fastapi.testclient import TestClient

from trdesk import data, measure, pipeline
from trdesk.api import app, state


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def test_features_never_use_a_later_week():
    tables = data.generate(n=40)
    full = pipeline.features(pipeline.load(tables))
    cut = {k: (v if k in ("patients", "counterfactual") else [r for r in v if r[1] <= 10]) for k, v in tables.items()}
    early = pipeline.features(pipeline.load(cut))
    for a, b in zip(full, early, strict=True):
        if a["week"] <= 10:
            assert {k: v for k, v in a.items() if k != "event_next_4w"} == {k: v for k, v in b.items() if k != "event_next_4w"}


def test_response_definition_and_missing_visit_rules():
    visits = {0: 30, 2: 28, 4: 14, 6: 13}
    assert measure.classify(visits, "MADRS", week=6) == "response"
    assert measure.classify(visits, "MADRS", week=10) == "not measurable"
    assert measure.classify(visits, "MADRS", week=10, rule="carry") == "response"
    assert measure.classify(visits, "MADRS", week=10, rule="nonresponse") == "relapse"
    assert measure.classify({0: 30, 2: 14, 4: 28}, "MADRS", week=4) != "response"


def test_each_source_passes_the_gate_on_its_own_evidence(client):
    ladder = client.get("/api/models").json()["ladder"]
    assert [s["ships"] for s in ladder] == [True, True, False]
    assert ladder[1]["low"] > 0


def test_adjustment_recovers_the_built_in_effect_that_the_naive_comparison_misses(client):
    large = measure.augmentation_effect(data.generate(n=8000))
    assert abs(large["adjusted"]["difference"] - large["built_in"]) < 0.02
    assert large["built_in"] - large["naive"]["difference"] > 0.04
    shown = client.get("/api/augmentation").json()
    assert shown["failed_trials_treated"] > shown["failed_trials_untreated"]
    assert shown["adjusted"]["low"] <= shown["built_in"] <= shown["adjusted"]["high"]


def test_device_change_raises_the_alarm_and_fallback_holds_the_alert_volume(client):
    d = client.get("/api/device-change").json()
    assert d["alarm"]
    assert d["after"]["flag_rate"] > 2 * d["before"]["flag_rate"]
    assert np.isclose(d["fallback"]["flag_rate"], 0.05, atol=0.005)


def test_review_list_and_patient_record(client):
    top = client.get("/api/review-list?week=12").json()["patients"]
    assert top == sorted(top, key=lambda p: -p["risk"]) and top[0]["reasons"]
    test_ids = {r["patient_id"] for r in state()["fitted"]["test"]}
    assert {p["patient"] for p in top} <= test_ids
    record = client.get(f"/api/patient/{top[0]['patient']}").json()
    assert len(record["weeks"]) == data.WEEKS


def test_pages_and_bad_input(client):
    assert "schizoaffective" in client.get("/").text.lower()
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/response?rule=guess").status_code == 422
    assert client.get("/api/patient/999999").status_code == 404
