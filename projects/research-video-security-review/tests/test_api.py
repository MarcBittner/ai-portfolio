from fastapi.testclient import TestClient

from rvsr import review
from rvsr.api import app

c = TestClient(app)


def test_pages_and_state():
    assert c.get("/health").json()["status"] == "ok"
    assert "participant video" in c.get("/").text
    assert len(c.get("/api/state").json()["designs"]) == len(review.DESIGNS)
    assert c.get("/api/report").json()["rows"]


def test_review_endpoint_without_model():
    r = c.post("/api/review", json={"text": review.DESIGNS[0]["text"]}).json()
    assert r["ai"] and r["web"] and "job" not in r
    assert c.get("/api/job/nope").status_code == 404
