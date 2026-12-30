from fastapi.testclient import TestClient

from growthdesk.main import app

client = TestClient(app)


def test_ladder_and_fix():
    start = client.get("/api/defaults").json()
    assert any(not r["go"] for r in client.post("/api/ladder", json=start).json()["rungs"])
    plan = client.post("/api/fix", json=start).json()["plan"]
    assert all(r["go"] for r in client.post("/api/ladder", json=plan).json()["rungs"])


def test_bad_input_names_the_field():
    out = client.post("/api/ladder", json={"nodes_target": 1})
    assert out.status_code == 422 and out.json()["detail"][0]["loc"][-1] == "nodes_target"


def test_page_says_data_is_made_up():
    assert "made up" in client.get("/").text
