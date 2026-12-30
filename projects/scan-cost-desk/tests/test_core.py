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


def test_a_visitors_own_query_is_costed_and_never_run(monkeypatch):
    def refuse(sql):
        raise AssertionError("ran " + sql)

    monkeypatch.setattr(warehouse, "run", refuse)
    j = compare("SELECT repeat(raw_payload, 1000000) FROM app_events WHERE dt IN ('2026-12-01', '2026-12-02')").json()["before"]
    assert j["ran"] is False and j["rows"] == [] and j["scans"][0]["partitions"] == 2


def test_a_dt_condition_that_cannot_be_worked_out_is_not_counted():
    j = compare("SELECT count(*) FROM app_events WHERE dt >= CURRENT_DATE - INTERVAL 7 DAY").json()["before"]
    assert j["scans"][0]["partitions"] == 180 and "cannot work out" in j["findings"][0]


@pytest.mark.parametrize("sql", ["DROP TABLE app_events", "SELECT 1; SELECT 2", "SELECT * FROM read_text('/etc/passwd')", "SELECT * FROM '/etc/passwd'", "SELECT * FROM information_schema.tables"])
def test_anything_but_one_select_over_the_tables_is_refused(sql):
    assert compare(sql).status_code == 422


def test_wrong_input_names_the_query():
    r = compare("SELECT count(*) FROM app_events", "SELECT nope FROM app_events")
    assert r.status_code == 422 and r.json()["detail"].startswith("Second query:")


@pytest.mark.parametrize("kind,published", [("clean", True), ("twice", False), ("no_campaign", False), ("cents", False), ("cut", False)])
def test_a_bad_day_is_held(kind, published):
    j = client.post(f"/api/load/{kind}").json()
    assert j["published"] is published, j["checks"]
    assert len({row[0] for row in j["mart"]}) == (2 if published else 1)
