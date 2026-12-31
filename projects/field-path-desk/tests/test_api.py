from fastapi.testclient import TestClient

from fieldpath.main import app

c = TestClient(app)


def test_page_and_health():
    assert c.get("/health").json() == {"status": "ok"}
    assert "Field path desk" in c.get("/").text


def test_diagnose_a_case():
    case = c.get("/api/cases").json()["cases"][0]
    assert c.post("/api/diagnose", json={"text": case["evidence"]}).json()["limit_key"] == "inflight"


def test_errors_are_sentences():
    for body, part in ((b"{}", "missing"), (b'{"text": "x"}', "evidence has no output")):
        r = c.post("/api/diagnose", content=body, headers={"Content-Type": "application/json"})
        assert r.status_code == 422 and part in r.json()["error"]
    assert "too long" in c.post("/api/builds", json={"text": "x" * 20001}).json()["error"]
