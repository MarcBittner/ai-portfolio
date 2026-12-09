from fastapi.testclient import TestClient

from searchgate.api import app

client = TestClient(app)


def test_pages_and_endpoints():
    assert client.get("/health").json()["status"] == "ok"
    assert "search-change-gate" in client.get("/").text
    patch = client.get("/changes").json()["changes"]["semantic-first"]["patch"]
    report = client.post("/review", json={"patch": patch}).json()
    assert report["verdict"] == "BLOCK" and "edismax" in report["solr_after"]
    qid = report["regressions"][0]["id"]
    assert client.post(f"/drill/{qid}", json={"patch": patch}).json()["before"]
    assert client.get("/eval").json()["passed"]


def test_bad_input_is_refused():
    assert client.post("/review", json={"patch": {"vector_weight": "x"}}).status_code == 422
    assert client.post("/drill/q99", json={"patch": {}}).status_code == 404
