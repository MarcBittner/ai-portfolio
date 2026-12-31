from fastapi.testclient import TestClient

from initdesk.api import app

client = TestClient(app)


def test_sample_evaluates_and_bad_input_names_the_field():
    plan = client.get("/api/sample").json()
    out = client.post("/api/evaluate", json=plan).json()
    assert out["totals"]["funded"] > 0
    assert out["brief"].startswith("Technology investment brief")
    plan["budget"] = -1
    bad = client.post("/api/evaluate", json=plan)
    assert bad.status_code == 422
    assert "budget" in str(bad.json()["detail"])
