import pytest
from fastapi.testclient import TestClient

from huntdesk import engine
from huntdesk.api import app
from huntdesk.kql import QueryError, to_sql

c = TestClient(app)


def test_kql_translates_where_project_take():
    sql, p = to_sql("DeviceProcessEvents | where FileName == 'rundll32.exe' | project DeviceName | take 5")
    assert sql == "SELECT DeviceName FROM DeviceProcessEvents WHERE FileName = ? ORDER BY 1 LIMIT 5" and p == ["rundll32.exe"]


def test_kql_summarize_counts_by_host():
    r = engine.query("kql", "DeviceNetworkEvents | summarize count() by DeviceName | sort by Count desc")
    assert r["columns"] == ["DeviceName", "Count"] and r["rows"][0][1] >= r["rows"][-1][1]


def test_kql_value_cannot_inject_sql():
    r = engine.query("kql", "SecurityEvent | where Account == \"x' OR '1'='1\"")
    assert r["rows"] == []


@pytest.mark.parametrize("q", ["Nope | take 1", "SecurityEvent | where Bad == 'x'", "SecurityEvent | join X", "SecurityEvent | where Account ~ 'x'"])
def test_kql_rejects_unsupported(q):
    with pytest.raises(QueryError):
        to_sql(q)


@pytest.mark.parametrize("q", ["DROP TABLE ThreatIntel", "SELECT 1; DELETE FROM ThreatIntel", "SELECT 1 -- x", "PRAGMA table_info(ThreatIntel)"])
def test_sql_console_is_read_only(q):
    with pytest.raises(QueryError):
        engine.query("sql", q)
    assert engine.query("sql", "SELECT COUNT(*) FROM ThreatIntel")["rows"] == [[3]]


def test_osquery_sees_host_views_only():
    assert engine.query("osquery", "SELECT host FROM processes WHERE cmdline LIKE '%MiniDump%'")["rows"] == [["WKS-0142"]]
    with pytest.raises(QueryError):
        engine.query("osquery", "SELECT * FROM ThreatIntel")


def test_runaway_query_is_stopped():
    with pytest.raises(QueryError):
        engine.query("sql", "SELECT COUNT(*) FROM SecurityEvent a, SecurityEvent b, SecurityEvent c, SecurityEvent d")


def test_guided_hunt_finds_the_story():
    d = c.get("/api/guided").json()
    hits = {s["id"]: s["hits"] for s in d["steps"]}
    assert hits == {"s1": 1, "s2": 1, "s3": 2, "s4": 2, "s5": 2}
    assert "198.51.100.23" in d["verdict"]


def test_coverage_flags_missing_gcia():
    assert c.get("/api/coverage").json()["gaps"] == ["GCIA"]


def test_collection_plan_hashes_and_bad_host():
    p = c.post("/api/collect", json={"host": "WKS-0142"}).json()
    assert len(p["manifest"]) == 4 and all(len(m["sha256"]) == 64 for m in p["manifest"])
    assert c.post("/api/collect", json={"host": "x; rm -rf /"}).status_code == 400


def test_verify_detects_tampering():
    path = "C:/Windows/Temp/lsass.dmp"
    assert c.post("/api/verify", json={"path": path, "content": "minidump header; size withheld, synthetic"}).json()["match"] is True
    assert c.post("/api/verify", json={"path": path, "content": "changed"}).json()["match"] is False


def test_health_and_index():
    assert c.get("/health").status_code == 200 and "Incident hunt query desk" in c.get("/").text
