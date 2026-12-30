from datetime import date

from fastapi.testclient import TestClient

from builddesk import desk
from builddesk.api import SAMPLES, app

client = TestClient(app)


def diagnose(log):
    res = client.post("/api/diagnose", json={"log": log})
    assert res.status_code == 200
    return res.json()


def test_each_sample_gets_its_cause():
    got = {name: diagnose(log)["id"] for name, log in SAMPLES.items()}
    assert got == {"A cached file is gone": "lost-blob", "Cluster full": "capacity", "Certificate": "cert", "Not in the rules": "unknown"}


def test_the_certificate_wins_over_the_generic_unavailable_line():
    out = diagnose(SAMPLES["Certificate"])
    assert out["id"] == "cert"
    assert "Cannot reach the cluster" in [a["title"] for a in out["also"]]


def test_evidence_and_facts_point_into_the_log():
    out = diagnose(SAMPLES["A cached file is gone"])
    assert out["evidence"][0]["line"] == 4
    assert out["facts"]["target"] == "//perception:fusion_test"
    assert out["facts"]["digest"].endswith("/48213")


def hand(incidents):
    return client.post("/api/handover", json={"day": "2026-03-10", "incidents": incidents}).json()


def test_no_note_while_an_incident_has_no_owner():
    out = hand(desk.INCIDENTS)
    assert out["ready"] is False and out["note"] == ""
    assert out["problems"] == [{"id": "INC-42", "missing": ["no owner", "no next step", "no time for the next customer update"]}]


def test_note_once_complete_and_resolved_ones_left_out():
    incidents = [dict(i) for i in desk.INCIDENTS]
    incidents[1].update(owner="US", next_step="Read the autoscaler log.", update_by="10:00")
    incidents[0]["status"] = "resolved"
    out = hand(incidents)
    assert out["ready"] is True and out["open"] == 1
    assert "INC-42" in out["note"] and "INC-41" not in out["note"] and "Owner: US." in out["note"]


def test_clocks_follow_daylight_saving():
    assert [c["time"] for c in desk.clocks(date(2026, 3, 10))] == ["Tue 17:00", "Tue 07:00", "Tue 02:00", "Tue 06:00"]
    assert [c["time"] for c in desk.clocks(date(2026, 7, 7))][:3] == ["Tue 17:00", "Tue 09:00", "Tue 03:00"]


def test_repeats_come_first_ordered_by_hours_lost():
    out = desk.patterns()
    assert [p["cause"] for p in out[:2]] == ["capacity", "lost-blob"]
    assert [p["recurring"] for p in out].count(True) == 2


def test_refuses_an_oversized_log():
    assert client.post("/api/diagnose", json={"log": "x" * 200_001}).status_code == 422
