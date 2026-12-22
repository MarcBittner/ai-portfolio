import csv
import io

import pytest
from fastapi.testclient import TestClient

from pointsdesk import data, rules
from pointsdesk.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset", json={})


def test_every_point_traces_to_a_sequence_clause_and_every_clause_has_a_point():
    for eq in data.EQUIPMENT:
        clauses = {c for c, _ in eq["sequence"]}
        assert {p["clause"] for p in eq["points"]} == clauses


@pytest.mark.parametrize("eq_id,model", [("CRAH-01", "DC-12"), ("CHWP", "DC-12"), ("PWR-A", "NG-4")])
def test_smallest_fit_meets_spare_and_protocols(eq_id, model):
    assert rules.smallest_fit(data.equipment(eq_id)) == model


def test_undersized_controller_is_rejected_with_reasons():
    body = client.post("/api/equipment/CRAH-01/controller", json={"model": "DC-8"}).json()
    fit = body["equipment"][0]["fit"]
    assert not fit["ok"]
    assert any("Universal inputs" in p for p in fit["problems"])
    assert any("Modbus RTU" in p for p in fit["problems"])


def findings(eq_id, rev):
    return {(f["tag"], f["severity"]) for f in rules.review(data.equipment(eq_id), rev)["findings"]}


def test_revision_a_catches_range_signal_protocol_and_missing_device():
    assert findings("CRAH-01", "A") == {
        ("UF-DP", "note"), ("RA-T", "reject"), ("RA-H", "reject"), ("LEAK", "reject"),
        ("VFD-SPD", "reject"), ("VFD-KW", "reject"), ("VFD-FLT", "reject"),
    }


@pytest.mark.parametrize("eq_id", ["CRAH-01", "CHWP", "PWR-A"])
def test_resubmittal_is_approved(eq_id):
    body = client.post(f"/api/equipment/{eq_id}/submittal", json={"revision": "B"}).json()
    review = next(e for e in body["equipment"] if e["id"] == eq_id)["review"]
    assert review["disposition"] == "Approved", review["findings"]


def test_failed_point_needs_a_note_and_opens_then_closes_a_punch_item():
    url = "/api/equipment/CHWP/points/P1-S/checkout"
    assert client.post(url, json={"result": "Fail", "note": " "}).status_code == 422
    body = client.post(url, json={"result": "Fail", "note": "Status stays off with pump running"}).json()
    assert [i["tag"] for i in body["progress"]["punch"]] == ["P1-S"]
    assert "DHA.CHWP.P1-S: Status stays off" in body["progress"]["text"]
    body = client.post(url, json={"result": "Pass", "note": ""}).json()
    assert body["progress"]["punch"] == []
    assert not body["progress"]["ready_for_acceptance"]


def test_points_schedule_download_lists_every_point_with_its_checkout():
    client.post("/api/equipment/PWR-A/points/MAIN-52/checkout", json={"result": "Pass"})
    rows = list(csv.DictReader(io.StringIO(client.get("/api/points.csv").text)))
    assert len(rows) == sum(len(e["points"]) for e in data.EQUIPMENT)
    assert next(r for r in rows if r["Object name"] == "DHA.PWR-A.MAIN-52")["Checkout"] == "Pass"


def test_page_health_and_unknown_ids():
    assert client.get("/health").json() == {"status": "ok"}
    assert "points and submittal desk" in client.get("/").text
    assert client.post("/api/equipment/NOPE/smallest-fit", json={}).status_code == 404
    assert client.post("/api/equipment/CHWP/points/NOPE/checkout", json={"result": "Pass"}).status_code == 404
