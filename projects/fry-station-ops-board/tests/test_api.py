import os

import pytest
from fastapi.testclient import TestClient

from fryboard import ai, db
from fryboard.api import app

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL")


@pytest.fixture
def client():
    db.reset()
    return TestClient(app)


def stores(client):
    return {s["id"]: s for s in client.get("/api/fleet").json()["stores"]}


def test_silence_is_not_counted_as_up_or_down(client):
    airport = stores(client)["airport"]
    assert airport["status"] == "No signal"
    assert (airport["silent_minutes"], airport["fault_minutes"], airport["uptime"]) == (75, 0, 100.0)


def test_worst_stores_come_first(client):
    assert [s["id"] for s in client.get("/api/fleet").json()["stores"]][:2] == ["airport", "mill"]


def test_buffered_upload_fills_the_gap_and_reveals_the_fault(client):
    first = client.post("/api/replay").json()
    assert first["duplicates"] == 6 and first["rejected"] == 2 and first["accepted"] > 75
    airport = stores(client)["airport"]
    assert (airport["silent_minutes"], airport["fault_minutes"]) == (0, 12)
    again = client.post("/api/replay").json()
    assert again["accepted"] == 0 and stores(client)["airport"] == airport


def test_bad_messages_are_reported_without_dropping_the_batch(client):
    good = {"id": "x1", "at": "2026-01-15T11:00:00", "kind": "heartbeat"}
    zoned = {**good, "id": "x2", "at": "2026-01-15T11:00:00Z"}
    no_item = {**good, "id": "x3", "kind": "basket"}
    result = client.post("/api/ingest", json={"store_id": "harbor", "messages": [good, zoned, no_item, 7]}).json()
    assert result == {"accepted": 1, "duplicates": 0, "rejected": 3}
    assert any("zone" in r["reason"] for r in client.get("/api/fleet").json()["rejects"])


def test_unknown_store(client):
    assert client.get("/api/stores/nowhere").status_code == 404
    assert client.post("/api/ingest", json={"store_id": "nowhere", "messages": []}).status_code == 404


def test_detail_totals_agree(client):
    d = client.get("/api/stores/mill").json()
    assert sum(s["minutes"] for s in d["segments"]) == 480
    assert sum(f["minutes"] for f in d["faults"]) == d["store"]["fault_minutes"] == 47
    assert sum(h["cooked"] for h in d["hours"]) == d["store"]["baskets"]


def test_model_report_is_used_only_when_its_numbers_match(client):
    d = client.get("/api/stores/mill").json()
    good = ai.report(d, chat=lambda *_: ("Faults stopped the station for 47 minutes.", "model"))
    assert good["source"] == "model"
    bad = ai.report(d, chat=lambda *_: ("The station was down 90 minutes.", "model"))
    assert bad["source"] == "Standard report (no model)" and "90" in bad["checked"]
    assert ai.problem(bad["text"], ai.facts(d), 0) == ""
    assert "repair" in ai.report(d, chat=lambda *_: ("We fixed the camera.", "model"))["checked"]


def test_report_must_mention_silence(client):
    d = client.get("/api/stores/airport").json()
    out = ai.report(d, chat=lambda *_: ("A fine shift.", "model"))
    assert "no signal" in out["text"] and "left out" in out["checked"]
