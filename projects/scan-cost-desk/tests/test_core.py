import pytest
from fastapi.testclient import TestClient

from scandesk.api import app, warehouse
from scandesk.presets import PRESETS

client = TestClient(app)


def compare(before, after="", **kw):
    return client.post("/api/compare", json={"before": before, "after": after, **kw})


def test_rewrites_read_less_and_keep_or_correct_the_answer():
    for preset in PRESETS:
        j = compare(preset["before"], preset["after"]).json()
        assert (j["after"]["bytes"] < j["before"]["bytes"]) is (preset["id"] != "cpi"), preset["id"]
        assert j["same_answer"] is (preset["id"] != "cpi"), preset["id"]
        assert j["before"]["findings"] and not j["after"]["findings"], (preset["id"], j["after"]["findings"])


def test_a_dt_filter_skips_partitions():
    scan = compare("SELECT count(*) FROM app_events WHERE dt >= DATE '2026-12-21'").json()["before"]["scans"][0]
    assert (scan["partitions"], scan["of"]) == (7, 180)
    wrapped = compare("WITH e AS (SELECT dt, country FROM app_events) SELECT country, count(*) FROM e WHERE dt = DATE '2026-12-01' GROUP BY 1").json()["before"]["scans"][0]
    assert wrapped["partitions"] == 1


def test_or_with_another_column_does_not_prune():
    scan = compare("SELECT count(*) FROM app_events WHERE dt = DATE '2026-12-01' OR country = 'PL'").json()["before"]["scans"][0]
    assert scan["partitions"] == 180


@pytest.mark.parametrize("sql", [
    "DROP TABLE app_events",
    "SELECT 1; SELECT 2",
    "COPY app_events TO '/tmp/x.csv'",
    "SELECT * FROM read_text('/etc/passwd')",
    "SELECT * FROM '/etc/passwd'",
    "SELECT * FROM information_schema.tables",
    "SELECT getenv('HOME')",
    "SELECT repeat('x', 1000000000)",
    "SELECT * FROM range(1000000000)",
    "SET memory_limit='10GB'",
    "ATTACH '/tmp/x.db'",
    "WITH RECURSIVE r AS (SELECT 1 AS n UNION ALL SELECT n FROM r) SELECT * FROM r",
])
def test_anything_but_a_plain_select_is_refused(sql):
    assert compare(sql).status_code == 422
    assert warehouse.run("SELECT count(*) FROM app_events")[1][0][0] == 360000


def test_wrong_input_names_the_query():
    r = compare("SELECT count(*) FROM app_events", "SELECT nope FROM app_events")
    assert r.status_code == 422 and r.json()["detail"].startswith("Second query:")


@pytest.mark.parametrize("kind,published", [("clean", True), ("twice", False), ("no_campaign", False), ("cents", False), ("cut", False)])
def test_a_bad_day_is_held(kind, published):
    j = client.post(f"/api/load/{kind}").json()
    assert j["published"] is published, j["checks"]
    assert len({row[0] for row in j["mart"]}) == (2 if published else 1)
