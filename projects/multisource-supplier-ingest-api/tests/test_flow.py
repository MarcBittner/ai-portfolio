import pytest
from fastapi.testclient import TestClient

from supplieringest import data
from supplieringest.api import app, reset
from supplieringest.stream import Log
from supplieringest.validate import validate


@pytest.fixture
def client():
    reset()
    return TestClient(app)


def test_json_portal_feed_is_quarantined_with_the_rules_that_fired():
    r = validate(data.feeds()["portal-json-messy"], set())
    counts = {x["rule"]: x["count"] for x in r["rules"]}
    assert r["verdict"] == "quarantine"
    assert counts["duplicate"] == 10 and counts["country"] == 4 and counts["lead_days"] == 3 and counts["readable"] == 1 and counts["supplier_id"] == 1


def test_edi_lines_with_missing_fields_are_unreadable_not_crashes():
    r = validate(data.feeds()["edi-flatfile-broken"], set())
    counts = {x["rule"]: x["count"] for x in r["rules"]}
    assert counts["readable"] == 15 and counts["reported_at"] == 75 and counts["lead_days"] == 20


def test_csv_feed_is_accepted_and_lead_days_become_integers():
    r = validate(data.feeds()["erp-csv-clean"], set())
    assert r["verdict"] == "accept" and all(isinstance(x["lead_days"], int) for x in r["clean"])


def test_added_value_counts_only_unknown_records():
    known = {(d["tenant"], d["supplier"], d["site"], d["part"], d["reported_at"]) for d in data.corpus()}
    r = validate(data.feeds()["already-have-it"], known)
    assert r["verdict"] == "accept" and r["already_known"] >= 130 and r["new_records"] <= 20


def test_publish_requires_validation_and_refuses_quarantine(client):
    assert client.post("/api/feeds/portal-json-messy/publish").status_code == 409
    assert client.post("/api/feeds/portal-json-messy/validate").json()["verdict"] == "quarantine"
    assert client.post("/api/feeds/portal-json-messy/publish").status_code == 409


def test_crash_then_replay_leaves_no_duplicates_and_zero_lag(client):
    client.post("/api/feeds/erp-csv-clean/validate")
    assert client.post("/api/feeds/erp-csv-clean/publish").json()["published"] == 240
    before = client.get("/api/log").json()["index"]["documents"]
    crashed = client.post("/api/consume", json={"crash_after": 100}).json()
    assert crashed["crashed"] and sum(crashed["lag"]) > 0
    done = client.post("/api/consume", json={}).json()
    assert sum(done["lag"]) == 0
    stats = client.get("/api/log").json()["index"]
    assert stats["documents"] == before + 240 and stats["duplicate_writes"] > 0


def test_same_supplier_always_lands_in_the_same_partition():
    log = Log(4)
    rec = {"tenant": "northwind-med", "supplier": "alder-fjord-11"}
    assert len({log.append(rec)[0] for _ in range(5)}) == 1


def test_search_never_crosses_tenants(client):
    a = client.get("/api/search", params={"q": "alder", "tenant": "northwind-med"}).json()
    b = client.get("/api/search", params={"q": "alder", "tenant": "tidewater-auto"}).json()
    assert all(h["tenant"] == "northwind-med" for h in a["hits"]) and all(h["tenant"] == "tidewater-auto" for h in b["hits"])
    assert client.get("/api/search", params={"q": "x", "tenant": "nope"}).status_code == 404


def test_part_search_lists_its_suppliers(client):
    r = client.get("/api/search", params={"q": "PN-1100", "tenant": "northwind-med"}).json()
    assert r["kind"] == "part" and r["total"] > 0 and r["pivot"]


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Multi-source supplier ingest API" in client.get("/").text
