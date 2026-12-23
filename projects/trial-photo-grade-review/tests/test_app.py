import pytest
from fastapi.testclient import TestClient

from photograde.app import app
from photograde.study import grader, wilson
from photograde.synth import photo
from photograde.vision import quality


@pytest.fixture
def client():
    with TestClient(app) as c:
        c.post("/api/reset")
        yield c


def study(client, sid="GL-201"):
    return client.get(f"/api/studies/{sid}").json()


def decide(client, rid, action, grade=None, reason="checked against photo", sid="GL-201"):
    body = {"action": action, "grade": grade, "reason": reason}
    return client.post(f"/api/studies/{sid}/records/{rid}/decision", json=body)


@pytest.mark.parametrize("fault", ["blurred", "underexposed", "overexposed"])
def test_quality_gate_catches_each_fault_and_passes_good_photos(fault):
    for seed in range(40):
        assert quality(photo(seed, seed % 4))["faults"] == []
        assert fault in quality(photo(seed, seed % 4, fault))["faults"]


def test_model_on_held_out_photos():
    assert grader().agreement > 0.8
    assert grader().kappa > 0.9


@pytest.mark.parametrize("sid", ["GL-201", "GL-305"])
def test_planted_problems_are_flagged(client, sid):
    data = study(client, sid)
    flags = {r["id"].removeprefix(sid + "-"): {f["code"] for f in r["flags"]} for r in data["queue"]}
    for key in ("103-30", "108-00", "114-90"):
        assert "photo_quality" in flags[key]
    for key in ("105-30", "110-00", "117-30"):
        assert "grade_disagreement" in flags[key]
    assert "visit_window" in flags["112-30"]
    assert "duplicate_photo" in flags["107-90"]
    assert "missing_grade" in flags["116-90"]
    assert [m["id"] for m in data["missing"]] == [f"{sid}-119-90"]


def test_review_view_never_shows_arm_and_results_stay_locked(client):
    data = study(client)
    assert all("arm" not in r for r in data["queue"])
    assert data["results"]["locked"] is False
    assert client.get("/api/studies/GL-201/dataset.csv").status_code == 409


def test_decision_rules(client):
    assert decide(client, "GL-201-103-30", "confirmed").status_code == 422
    assert decide(client, "GL-201-103-30", "corrected", 1).status_code == 422
    assert decide(client, "GL-201-105-30", "corrected", 9).status_code == 422
    assert decide(client, "GL-201-105-30", "confirmed", reason="  ").status_code == 422
    assert decide(client, "GL-201-101-00", "confirmed").status_code == 422
    assert decide(client, "GL-201-999-00", "confirmed").status_code == 404
    assert decide(client, "GL-201-105-30", "corrected", 1).status_code == 200


def test_closing_every_flag_opens_results_and_dataset(client):
    for r in study(client)["queue"]:
        codes = {f["code"] for f in r["flags"]}
        action = "excluded" if codes & {"photo_quality", "duplicate_photo", "missing_grade"} else "confirmed"
        assert decide(client, r["id"], action).status_code == 200
    data = study(client)
    assert data["kpis"]["open"] == 0
    table = {(t["visit"], t["arm"]): t for t in data["results"]["table"]}
    assert table["Day 30", "Active"]["rate"] > table["Day 30", "Placebo"]["rate"]
    csv = client.get("/api/studies/GL-201/dataset.csv").text.splitlines()
    assert csv[0].startswith("study,subject,site,arm")
    assert len(csv) == data["kpis"]["records"] + 1


def test_photo_and_pages(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "Trial photo grade review" in client.get("/").text
    res = client.get("/api/studies/GL-201/photos/GL-201-101-00.png?lines=true")
    assert res.headers["content-type"] == "image/png"


def test_wilson():
    assert wilson(0, 0) == (None, None)
    low, high = wilson(5, 10)
    assert low == pytest.approx(0.237, abs=0.002) and high == pytest.approx(0.763, abs=0.002)
