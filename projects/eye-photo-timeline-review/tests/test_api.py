from fastapi.testclient import TestClient

from eye_timeline.api import app

c = TestClient(app)


def test_pages_and_photo():
    assert c.get("/health").json()["ok"]
    assert "Eye photo timeline" in c.get("/").text
    assert c.get("/api/photo?spot=0.5").headers["content-type"] == "image/png"
    assert c.get("/api/photo?light=9").status_code == 422
    assert len(c.get("/api/patients").json()["patients"]) == 4


def test_assess_review_and_record():
    r = c.post("/api/assess", json={"patient_id": "p1"}).json()
    assert r["result"]["action"] == "see_today"
    bad = {"patient_id": "p1", "decision": "confirm", "final_action": "continue_plan"}
    assert c.post("/api/review", json=bad).status_code == 400
    ok = c.post("/api/review", json={**bad, "final_action": "see_today"}).json()
    assert ok["confirmed"] >= 1
    kinds = {e["kind"] for e in c.get("/api/dataset/p1").json()["events"]}
    assert kinds == {"image", "symptom", "treatment", "clinician_decision"}


def test_preset_upload_and_template_draft():
    r = c.post("/api/assess", json={"patient_id": "p2", "preset": "spot"}).json()
    assert r["result"]["action"] == "see_this_week"
    d = c.post("/api/draft", json={"patient_id": "p2", "preset": "dark", "use_model": False}).json()
    assert "again" in d["message"]
    assert c.post("/api/assess", json={"patient_id": "zz"}).status_code == 404
