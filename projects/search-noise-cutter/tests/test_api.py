from fastapi.testclient import TestClient

from noisecut.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "Search noise cutter" in c.get("/").text


def test_search_returns_funnel_answer_and_baseline():
    r = c.post("/search", json={"query": "can I fly with a lithium power bank"}).json()
    assert r["kept"] == 4 and r["funnel"]["spam"] == 3 and r["funnel"]["duplicate"] == 2
    assert r["answer"]["provider"]["tier"] == "offline" and r["answer"]["claims"]
    assert len(r["baseline"]) == 5


def test_off_corpus_and_validation():
    r = c.post("/search", json={"query": "how do I renew a passport"}).json()
    assert r["status"] == "abstained" and r["answer"]["claims"] == []
    assert c.post("/search", json={"query": "ab"}).status_code == 422
    assert c.post("/search", json={"query": "valid query here", "provider": "x"}).status_code == 422


def test_pages_eval_guided():
    assert len(c.get("/pages").json()) == 42
    assert c.get("/pages/pb-1").json()["site"] == "flightnotes.example"
    assert c.get("/pages/nope").status_code == 404
    assert c.get("/eval").json()["passed"] is True
    assert len(c.get("/guided").json()) == 4
