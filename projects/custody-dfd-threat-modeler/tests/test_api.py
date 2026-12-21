from fastapi.testclient import TestClient

from cdtm import api

c = TestClient(api.app)


def test_health_and_page():
    assert c.get("/health").json() == {"status": "ok"}
    page = c.get("/").text
    assert "Custody data-flow threat modeler" in page and "Synthetic" in page


def test_samples_and_analyze_round_trip():
    names = [s["key"] for s in c.get("/api/samples").json()]
    assert names == ["withdrawal-v1", "withdrawal-v2", "lightning"]
    d = c.get("/api/samples/withdrawal-v1").json()
    r = c.post("/api/analyze", json={"design": d}).json()
    assert r["verdict"]["call"] == "HOLD"


def test_apply_returns_delta():
    d = c.get("/api/samples/withdrawal-v1").json()
    top = c.post("/api/analyze", json={"design": d}).json()["next_changes"][0]
    o = c.post("/api/apply", json={"design": d, "change": top["change"]}).json()
    assert o["delta"]["after"]["exposure"] < o["delta"]["before"]["exposure"]


def test_bad_design_is_422_and_unknown_sample_404():
    d = c.get("/api/samples/withdrawal-v1").json()
    d["components"][0]["kind"] = "nope"
    assert c.post("/api/analyze", json={"design": d}).status_code == 422
    assert c.get("/api/samples/x").status_code == 404


def test_exports():
    d = c.get("/api/samples/lightning").json()
    assert c.post("/api/register.csv", json={"design": d}).text.startswith("id,element")
    assert "Security design review" in c.post("/api/review.md", json={"design": d}).text
