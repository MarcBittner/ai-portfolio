import pytest
from fastapi.testclient import TestClient

from exceptions_model import data, model
from exceptions_model.api import app
from exceptions_model.pipeline import Service


@pytest.fixture
def svc():
    return Service()


def check(report, start):
    return next(c for c in report["gate"]["checks"] if c["check"].startswith(start))


def test_dataset_drops_duplicates_leaks_and_phone_numbers(svc):
    held = {model.clean(t) for t, _ in data.held_out()}
    texts = [t for t, _ in svc.pool]
    assert len(texts) == len(set(texts))
    assert not held & set(texts)
    assert not any(model.PHONE.search(t) for t in texts)
    assert svc.stats["duplicates_dropped"] and svc.stats["held_out_leaks_dropped"] and svc.stats["phones_masked"]


def test_distilled_only_is_blocked_for_falling_back_too_often(svc):
    report = svc.fit(False)["report"]
    assert not report["gate"]["pass"]
    assert not check(report, "at most")["pass"]
    with pytest.raises(ValueError):
        svc.ship()


def test_fine_tuned_ships_and_rolls_back(svc):
    assert svc.fit()["report"]["gate"]["pass"]
    assert svc.ship()["live"]["name"] == "Distilled + fine-tuned"
    assert svc.rollback()["live"]["release_id"] == "rules"


def test_release_id_is_reproducible(svc):
    assert svc.fit()["release_id"] == Service().fit()["release_id"]


def test_safety_note_goes_to_a_person(svc):
    svc.fit()
    svc.ship()
    out = svc.classify("aggressive dog at the gate")
    assert (out["label"], out["path"]) == ("safety_risk", "person")


def test_drift_raises_the_alarm_and_corrections_clear_it(svc):
    svc.fit()
    svc.ship()
    assert not svc.traffic("normal")["monitor"]["alarm"]
    assert svc.traffic("drift")["monitor"]["alarm"]
    svc.add_corrections()
    assert svc.fit()["report"]["gate"]["pass"]
    svc.ship()
    assert not svc.traffic("drift")["monitor"]["alarm"]


def test_api():
    client = TestClient(app)
    client.post("/api/reset")
    assert client.get("/health").status_code == 200
    assert client.post("/api/ship").status_code == 409
    assert client.post("/api/train", json={"fine_tune": True}).json()["report"]["gate"]["pass"]
    assert client.get("/api/report?notes_per_day=0").status_code == 422
