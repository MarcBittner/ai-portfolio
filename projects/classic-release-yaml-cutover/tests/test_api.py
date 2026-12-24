from fastapi.testclient import TestClient

from releasecutover.api import app

client = TestClient(app)


def test_cut_over_is_refused_until_the_rehearsal_matches_then_allowed():
    naive = client.post("/api/convert", json={"controls": False}).json()["yaml"]
    refused = client.post("/api/cutover", json={"yaml": naive, "environments": {}})
    assert refused.status_code == 409 and len(refused.json()["differences"]) == 7
    fixed = client.post("/api/convert", json={"controls": True}).json()["yaml"]
    checks = client.get("/api/checks").json()
    ok = client.post("/api/cutover", json={"yaml": fixed, "environments": checks})
    assert ok.status_code == 200 and ok.json()["record"]
    typo = fixed.replace("environment: billing-prod", "environment: billing-prdo")
    assert client.post("/api/cutover", json={"yaml": typo, "environments": checks}).status_code == 409


def test_errors_say_what_is_wrong():
    assert client.post("/api/cutover", json={"yaml": "", "environments": {}}).status_code == 409
    bad = client.post("/api/rehearse", json={"yaml": "stages: [", "environments": {}})
    assert bad.status_code == 422 and "YAML" in bad.json()["detail"]
    assert client.post("/api/rehearse", json={"yaml": "x" * 30000, "environments": {}}).status_code == 422


def test_health_and_first_screen():
    assert client.get("/health").status_code == 200
    assert "classic release" in client.get("/").text.lower()
    start = client.get("/api/sample").json()
    assert [s["name"] for s in start["stages"]] == ["Dev", "QA", "Prod"]
    assert all(r["new"] is None for r in start["rows"])
