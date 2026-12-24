import pytest
from fastapi.testclient import TestClient

from feedcheck import data
from feedcheck.api import app, reset
from feedcheck.stream import Log
from feedcheck.validate import validate


@pytest.fixture
def client():
    reset()
    return TestClient(app)


def test_messy_feed_is_quarantined_with_the_rules_that_fired():
    r = validate(data.feeds()["resolver-export-messy"]["records"], set())
    counts = {x["rule"]: x["count"] for x in r["rules"]}
    assert r["verdict"] == "quarantine"
    assert counts["duplicate"] == 10 and counts["ip_valid"] == 4 and counts["domain_syntax"] == 2 and counts["domain_case"] == 4


def test_upper_case_is_normalised_not_rejected():
    rec = {"domain": "Harbor-Lumen1.example", "ip": "192.0.2.1", "seen_at": "2026-11-01T00:00:00+00:00", "registrar": "X"}
    r = validate([rec], set())
    assert r["bad_rows"] == 0 and r["clean"][0]["domain"] == "harbor-lumen1.example"


def test_added_value_counts_only_unknown_domains():
    known = {d["domain"] for d in data.corpus()}
    r = validate(data.feeds()["already-have-it"]["records"], known)
    assert r["verdict"] == "accept" and r["already_known"] >= 190 and r["new_domains"] <= 30


def test_publish_requires_validation_and_refuses_quarantine(client):
    assert client.post("/api/feeds/partner-feed-broken/publish").status_code == 409
    assert client.post("/api/feeds/partner-feed-broken/validate").json()["verdict"] == "quarantine"
    assert client.post("/api/feeds/partner-feed-broken/publish").status_code == 409


def test_crash_then_replay_leaves_no_duplicates_and_zero_lag(client):
    client.post("/api/feeds/registrar-dump-clean/validate")
    assert client.post("/api/feeds/registrar-dump-clean/publish").json()["published"] == 240
    before = client.get("/api/log").json()["index"]["documents"]
    crashed = client.post("/api/consume", json={"crash_after": 100}).json()
    assert crashed["crashed"] and sum(crashed["lag"]) > 0
    done = client.post("/api/consume", json={}).json()
    assert sum(done["lag"]) == 0
    stats = client.get("/api/log").json()["index"]
    assert stats["documents"] == before + 240 and stats["duplicate_writes"] > 0


def test_same_key_always_lands_in_the_same_partition():
    log = Log(4)
    assert len({log.partition_for("harbor-lumen1.example") for _ in range(5)}) == 1


def test_search_by_address_pivots_to_other_domains(client):
    ip = "192.0.2.1"
    r = client.get("/api/search", params={"q": ip}).json()
    assert r["kind"] == "ip" and r["total"] > 0 and r["pivot"]


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Domain feed ingest validator" in client.get("/").text


def test_underscore_dns_names_are_accepted_and_junk_is_not():
    rec = {"ip": "192.0.2.1", "seen_at": "2026-11-01T00:00:00+00:00", "registrar": "X"}
    assert validate([{**rec, "domain": "_dmarc.example.com"}, {**rec, "domain": "_sip._tcp.example.com"}], set())["bad_rows"] == 0
    assert validate([{**rec, "domain": "bad_name!.example"}], set())["bad_rows"] == 1


def test_repeats_are_counted_apart_from_bad_rows():
    r = validate(data.feeds()["resolver-export-messy"]["records"], set())
    assert (r["bad_rows"], r["repeats"], r["rows"], r["verdict"]) == (6, 10, 231, "quarantine")


def test_one_visitor_does_not_change_another():
    one, two = TestClient(app), TestClient(app)
    one.post("/api/feeds/registrar-dump-clean/validate")
    one.post("/api/feeds/registrar-dump-clean/publish")
    one.post("/api/consume", json={})
    assert one.get("/api/log").json()["index"]["documents"] == 540
    assert two.get("/api/log").json()["index"]["documents"] == 300
    two.post("/api/reset")
    assert one.get("/api/log").json()["index"]["documents"] == 540


def test_publishing_twice_adds_nothing(client):
    client.post("/api/feeds/registrar-dump-clean/validate")
    client.post("/api/feeds/registrar-dump-clean/publish")
    again = client.post("/api/feeds/registrar-dump-clean/publish").json()
    assert again["already"] and again["published"] == 0 and sum(again["lag"]) == 240


def test_crash_reports_committed_and_uncommitted_rows(client):
    client.post("/api/feeds/registrar-dump-clean/validate")
    client.post("/api/feeds/registrar-dump-clean/publish")
    crashed = client.post("/api/consume", json={"crash_after": 100}).json()
    assert (sum(crashed["committed"]), crashed["uncommitted"]) == (60, 40)
    client.post("/api/consume", json={})
    assert client.get("/api/log").json()["index"]["duplicate_writes"] == 40
