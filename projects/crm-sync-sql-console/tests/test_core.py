import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient

from syncdesk import api, data, guard, sync
from syncdesk.sources import Hubspot, Salesforce


@pytest.fixture(scope="session")
def template(tmp_path_factory):
    path = tmp_path_factory.mktemp("tpl") / "t.db"
    data.build(str(path))
    return path


@pytest.fixture()
def db(template, tmp_path):
    path = tmp_path / "t.db"
    shutil.copy(template, path)
    c = sqlite3.connect(path)
    yield c
    c.close()


def test_full_sync_retries_429_drops_duplicate_and_rejects_missing_email(db):
    sleeps = []
    r = sync.run(db, "salesforce", "full", sleep=sleeps.append)
    assert r["retries"] == 1 and sleeps == [0.4]
    assert r["duplicates"] > 0 and r["rejected"] == 3
    assert r["upserted"] == db.execute("SELECT COUNT(*) FROM contacts WHERE source='salesforce'").fetchone()[0] == 2400 - 3


def test_retry_gives_up_after_limit(db):
    class Stubborn(Salesforce):
        def query(self, cursor, since=0):
            from syncdesk.sources import RateLimited
            raise RateLimited(1)

    with pytest.raises(Exception, match="429"):
        sync.run(db, "salesforce", "full", sf=Stubborn(), sleep=lambda s: None)


def test_incremental_fetches_only_changed_records(db):
    first = sync.run(db, "hubspot", "full", hs=Hubspot(), sleep=lambda s: None)
    again = sync.run(db, "hubspot", "incremental", hs=Hubspot(), sleep=lambda s: None)
    assert first["upserted"] == 2400 and again["fetched"] == 0


def test_sources_overlap_on_normalized_email(db):
    sync.run(db, "salesforce", "full", sleep=lambda s: None)
    sync.run(db, "hubspot", "full", sleep=lambda s: None)
    both = db.execute("SELECT COUNT(*) FROM (SELECT email FROM contacts GROUP BY email HAVING COUNT(DISTINCT source)=2)").fetchone()[0]
    assert 1100 < both <= 1200


@pytest.mark.parametrize("sql", ["DELETE FROM events", "SELECT 1; DROP TABLE events", "PRAGMA writable_schema=1", "WITH x AS (SELECT 1) DELETE FROM events"])
def test_guard_rejects_writes(db, sql):
    with pytest.raises(guard.Rejected):
        guard.run_select(db, sql)
    assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == data.EVENTS


def test_guard_stops_runaway_query(db, monkeypatch):
    monkeypatch.setattr(guard, "MAX_SECONDS", 0.05)
    with pytest.raises(guard.Rejected, match="stopped"):
        guard.run_select(db, "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n) SELECT COUNT(*) FROM n")


def test_guard_caps_rows(db):
    r = guard.run_select(db, "SELECT id FROM events")
    assert len(r["rows"]) == guard.MAX_ROWS and r["truncated"]


def test_http_flow(template, tmp_path, monkeypatch):
    shutil.copy(template, tmp_path / "h.db")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "h.db"))
    monkeypatch.setattr("time.sleep", lambda s: None)
    c = TestClient(api.app)
    assert c.get("/health").status_code == 200
    assert c.post("/api/sync", json={"source": "salesforce"}).json()["upserted"] > 2000
    assert c.post("/api/sync", json={"source": "hubspot"}).json()["upserted"] == 2400
    assert c.post("/api/sync", json={"source": "nope"}).status_code == 422
    for s in api.SAMPLES:
        r = c.post("/api/sql", json={"sql": s["sql"]})
        assert r.status_code == 200 and r.json()["rows"], s["title"]
    assert c.post("/api/sql", json={"sql": "DROP TABLE events"}).status_code == 400
