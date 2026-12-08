import pytest
from fastapi.testclient import TestClient

from ragbench.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    from ragbench import llm
    monkeypatch.setattr(llm, "OPENROUTER_API_KEY", None)
    monkeypatch.setattr(llm, "reachable", lambda timeout=1.5: False)


def test_health_and_index():
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["docs"] == 60
    r = client.get("/")
    assert r.status_code == 200 and "rag-lab" in r.text


def test_providers_lists_axes():
    p = client.get("/providers").json()
    assert p["axes"]["retrievals"] == ["dense", "bm25", "hybrid"]
    assert p["max_sweep"] == 24
    assert p["available"]["mock"] is True


def test_corpus_and_findings():
    c = client.get("/corpus").json()
    assert len(c["docs"]) == 60 and len(c["queries"]) >= 40
    f = client.get("/findings").json()
    assert len(f["findings"]) == 2 and len(f["top3"]) == 3


def test_run_returns_per_query_detail():
    r = client.post("/run", json={"config": {"retrieval": "bm25", "chunk_size": 32,
                                             "overlap": 0}}).json()
    assert r["n_queries"] == len(r["per_query"])
    assert r["metrics"]["mrr"] > 0.9


def test_sweep_default_and_sorting():
    g = client.get("/default-grid").json()
    r = client.post("/sweep", json=g).json()
    assert r["n_configs"] == 24
    mrrs = [x["metrics"]["mrr"] for x in r["leaderboard"]]
    assert mrrs == sorted(mrrs, reverse=True)
    assert [x["rank"] for x in r["leaderboard"]] == list(range(1, 25))
    by = client.post("/sweep", json={**g, "sort_by": "hit_at_1"}).json()
    h1 = [x["metrics"]["hit_at_1"] for x in by["leaderboard"]]
    assert h1 == sorted(h1, reverse=True)


def test_sweep_over_cap_is_422():
    r = client.post("/sweep", json={"chunkers": ["fixed", "sentence", "recursive"],
                                    "sizes": [16, 32],
                                    "retrievals": ["dense", "bm25", "hybrid"],
                                    "rerankers": ["none", "lexical"]})
    assert r.status_code == 422 and "cap" in r.json()["detail"]


def test_query_shows_chunks_with_gold_flag():
    q = "How many requests per minute does the cloud API permit?"
    r = client.post("/query", json={"query": q, "config": {"retrieval": "bm25"}}).json()
    assert r["results"][0]["doc_id"] == "d48" and r["results"][0]["is_gold"] is True
    assert r["results"][0]["score"] >= r["results"][1]["score"]


def test_query_freeform_has_no_gold():
    r = client.post("/query", json={"query": "unrelated zebra question"}).json()
    assert all(not x["is_gold"] for x in r["results"])
