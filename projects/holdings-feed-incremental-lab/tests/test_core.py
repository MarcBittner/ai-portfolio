from fastapi.testclient import TestClient

from lab import feeds, pipeline
from lab.api import app


def test_batch_one_quarantines_missing_price_and_loads_rest():
    p = pipeline.Pipeline()
    r = p.run_batch(1)
    assert r["rows_quarantined"] == 1
    assert r["inserted"] == 17
    assert p.state()["quarantine"][0]["rule"] == "missing_price"


def test_batch_two_rules_duplicates_and_deltas():
    p = pipeline.Pipeline()
    p.run_batch(1)
    r = p.run_batch(2)
    rules = {q["rule"] for q in p.state()["quarantine"] if q["batch"] == 2}
    assert rules == {"negative_quantity", "price_outlier", "unknown_security"}
    assert r["duplicates"] == 1
    assert r["updated"] >= 1 and r["unchanged"] >= 1


def test_replay_is_idempotent():
    p = pipeline.Pipeline()
    p.run_batch(1)
    first = p.run_batch(2)
    gold_before = len(p.state()["gold"])
    again = p.run_batch(2)
    assert again["status"] == "replay"
    assert again["inserted"] == 0 and again["updated"] == 0
    assert len(p.state()["gold"]) == gold_before
    assert p.state()["bronze_rows"] == 18 + len(feeds.batch(2))
    assert first["gold_rows"] > 0


def test_replay_after_a_newer_batch_keeps_newer_values():
    p = pipeline.Pipeline()
    for n in (1, 2, 3):
        p.run_batch(n)
    curated = "SELECT * EXCLUDE (loaded_batch) FROM silver ORDER BY portfolio, security_id"
    before = p.db.execute(curated).fetchall()
    for n in (2, 1):
        again = p.run_batch(n)
        assert again["updated"] == 0 and again["gold_rows"] == 0
    assert p.db.execute(curated).fetchall() == before


def test_batch_three_restores_row_quarantined_in_batch_one():
    p = pipeline.Pipeline()
    for n in (1, 2, 3):
        p.run_batch(n)
    lin = p.lineage("LTC-A", "US46625H100")
    assert lin["quarantine"][0]["batch"] == 1
    assert lin["gold"][0]["change"] == "insert"


def test_incremental_equals_full_refresh_and_scans_less():
    rv = pipeline.review()
    assert rv["same_result"] is True
    assert rv["incremental"]["scanned_total"] < rv["full"]["scanned_total"]


def test_api_walk():
    c = TestClient(app)
    c.post("/api/reset")
    assert c.get("/health").status_code == 200
    assert c.post("/api/batch/9").status_code == 404
    assert c.post("/api/batch/1").json()["status"] == "applied"
    assert c.get("/api/state").json()["next_batch"] == 2
    assert c.get("/api/review").json()["same_result"] is True
