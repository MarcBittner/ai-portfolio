from fastapi.testclient import TestClient

from loadq.api import app
from loadq.pipeline import Warehouse


def totals(w):
    return [w.report("as_applied"), w.insurance(), w.rows("SELECT * FROM dim_borrower ORDER BY borrower_key")]


def loaded():
    w = Warehouse()
    w.run()
    w.map_column()
    assert w.run()["status"] == "loaded"
    return w


def test_yesterday_is_stale_but_clean():
    s = Warehouse().state()
    assert not s["trusted"]
    assert all(f["stale"] for f in s["freshness"])
    assert not any(c["failing_rows"] for c in s["checks"])


def test_renamed_column_stops_the_load():
    w = Warehouse()
    before = totals(w)
    result = w.run()
    assert result["status"] == "stopped" and "apr_pct" in result["message"]
    assert totals(w) == before


def test_crash_rolls_back_every_table_then_retry_matches_a_clean_run():
    w = Warehouse()
    w.map_column()
    before = totals(w)
    assert w.run(crash=True)["status"] == "failed"
    assert totals(w) == before
    w.run()
    assert totals(w) == totals(loaded())


def test_running_the_batch_twice_changes_nothing():
    w = loaded()
    before = totals(w)
    message = w.run()["message"]
    assert "added 0 applications" in message and "set aside 2 bad rows" in message
    assert totals(w) == before


def test_bad_rows_are_set_aside_and_the_rest_loads():
    s = loaded().state()
    assert s["trusted"]
    assert {q["rule"] for q in s["quarantine"]} == {"apr_out_of_range", "funded_before_applied"}


def test_every_band_has_funded_loans():
    assert all(r["funded"] > 0 for r in loaded().report("as_applied"))


def test_history_keeps_the_band_at_application_time():
    w = loaded()
    then, now = w.report("as_applied"), w.report("current")
    assert sum(r["applications"] for r in then) == sum(r["applications"] for r in now) == 63
    assert now[0]["applications"] > then[0]["applications"]
    assert len(w.state()["borrower_history"]) == 6


def test_api_keeps_visitors_apart_and_resets():
    client = TestClient(app)
    a, b = {"X-Visitor": "a"}, {"X-Visitor": "b"}
    client.post("/api/map-column", headers=a)
    assert client.post("/api/run", json={}, headers=a).json()["status"] == "loaded"
    assert client.get("/api/state", headers=a).json()["trusted"]
    assert not client.get("/api/state", headers=b).json()["trusted"]
    client.post("/api/reset", headers=a)
    assert not client.get("/api/state", headers=a).json()["trusted"]
    assert client.get("/api/state?history=x", headers=a).status_code == 422
    assert client.get("/").status_code == 200
