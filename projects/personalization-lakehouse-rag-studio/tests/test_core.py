from fastapi.testclient import TestClient

from plakehouse import agent, data, lakehouse, recommend
from plakehouse.api import app
from plakehouse.vectors import Index

c = TestClient(app)


def test_quarantine_and_dedupe():
    db, rep = lakehouse.build(2)
    b1, b2 = rep["batches"]
    assert b1["failed_rules"] == {"missing_user": 1, "unknown_item": 1}
    assert b2["duplicates_merged"] == 3 and b2["failed_rules"] == {"bad_action": 1, "unknown_user": 1}
    clean = len(data.events(1)) + len(data.events(2)) - 2 - 2 - 3
    assert rep["tables"]["silver_events"] == clean


def test_gold_cooccur_is_symmetric():
    db, _ = lakehouse.build(2)
    pairs = {(a, b): n for a, b, n in db.execute("SELECT a, b, n FROM gold_cooccur")}
    assert all(pairs[(b, a)] == n for (a, b), n in pairs.items())


def test_cold_start_falls_back_to_popularity():
    db, _ = lakehouse.build(2)
    out = recommend.Model(db).recommend("U041")
    assert out["cold_start"] and out["mode"] == "popularity" and len(out["items"]) == 5


def test_hybrid_excludes_seen_and_explains():
    db, _ = lakehouse.build(2)
    m = recommend.Model(db)
    out = m.recommend("U001")
    assert out["history"] > 0 and not {i["item_id"] for i in out["items"]} & set(m.seen["U001"])
    assert all(i["reasons"] for i in out["items"])


def test_hybrid_beats_popularity_offline():
    res = recommend.evaluate()
    assert res["hit_rate"]["hybrid"] > res["hit_rate"]["popularity"]


def test_vector_search_finds_the_right_passage():
    idx = Index(data.DOCS)
    assert idx.search("new member with no events")[0]["title"] == "Cold start"
    assert idx.search("how to chunk documents for retrieval")[0]["title"] == "Retrieval and chunking"
    assert idx.search("zzzz qqqq") == []


def test_agent_routes_to_tools():
    db, _ = lakehouse.build(2)
    assert agent.route("What should U003 look at next?") == "recommend"
    assert agent.route("Which opportunities are most popular?") == "sql"
    assert agent.route("How should retrieval chunk documents?") == "search"
    out = agent.ask(db, "How should retrieval chunk documents?", "U001")
    assert out["answered_by"] == "extract" and "short passages" in out["answer"]


def test_api_endpoints():
    assert c.get("/health").json()["status"] == "ok"
    assert "lakehouse" in c.get("/").text.lower()
    assert c.get("/api/sql?q=hello there").json()["answered"] is False
    assert c.get("/api/sql?q=quarantine").json()["answered"]
    assert c.post("/api/ask?q=What should U002 look at next?").json()["trace"]["tool"] == "recommend"
