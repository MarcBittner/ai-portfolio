from fastapi.testclient import TestClient

from woreport.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "by Work Order" in client.get("/").text


def test_state_and_report():
    assert len(client.post("/api/state", json={}).json()["findings"]) == 5
    report = client.post("/api/report.md", json={"moves": {"eks-partner-gateway": "AWS IL5"}}).text
    assert "Cloud Security and Performance Optimization Report" in report
    assert "eks-partner-gateway: violation" not in report


def test_bad_input_is_422():
    for body in ({"plan": "not json"}, {"plan": "{}"}, {"moves": {"nope": "AWS IL4"}}):
        assert client.post("/api/state", json=body).status_code == 422
