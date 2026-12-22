import json

import pytest
from fastapi.testclient import TestClient

from pumpdesk.agents import investigate, rank, verdict
from pumpdesk.ai import handover
from pumpdesk.api import app
from pumpdesk.site import load_sites

SITES = load_sites()
client = TestClient(app)


@pytest.fixture(autouse=True)
def clean():
    client.post("/api/reset")


@pytest.mark.parametrize("site,asset,cause", [
    ("refinery-crude", "P-101A", "cavitation"),
    ("refinery-crude", "P-205B", "bearing"),
    ("chemical-batch", "P-310", "seal"),
    ("chemical-batch", "P-412", None),
])
def test_each_alarm_gets_its_cause_or_an_honest_unclear(site, asset, cause):
    case = investigate(SITES[site], asset)
    assert case["cause"] == cause
    assert case["documents"]


def test_graph_brings_in_the_strainer_and_the_standby_pump():
    case = investigate(SITES["refinery-crude"], "P-101A")
    assert "PDI-101A" in {t["tag"] for t in case["trends"]}
    assert case["work_order"]["steps"][0] == "Start standby pump P-101B and stop P-101A"


def test_no_change_in_any_sensor_names_no_cause():
    quiet = [{"kind": k, "direction": "steady", "tag": "X-1", "name": "x", "before": 1, "now": 1, "unit": ""}
             for k in ("vibration", "bearing_temp", "suction_pressure", "motor_current")]
    assert verdict(rank(quiet)) is None


@pytest.mark.parametrize("note,why", [
    ("P-101A is failing. Suction fell to 0.3 bar.", "numbers"),
    ("P-101A is failing. Check P-999.", "not in this case"),
    ("The pump is failing. Stop it.", "did not name"),
    ("P-101A vibration went up", "full sentences"),
])
def test_model_note_that_disagrees_with_the_readings_is_replaced(note, why):
    case = investigate(SITES["refinery-crude"], "P-101A")
    out = handover(case, chat=lambda *a: (note, "model"))
    assert out["source"] == "Fixed template (no model)"
    assert why in out["checked"]


def test_value_counts_only_after_approval_and_a_confirmed_fault():
    base = "/api/orders/refinery-crude:P-101A"
    client.post("/api/sites/refinery-crude/investigate/P-101A")
    assert client.post(f"{base}/outcome", json={"found": True}).status_code == 409
    assert client.post(f"{base}/review", json={"decision": "rejected"}).status_code == 409
    client.post(f"{base}/review", json={"decision": "approved"})
    assert client.get("/api/sites/refinery-crude/summary").json()["net_value"] == 0
    client.post(f"{base}/outcome", json={"found": True})
    summary = client.get("/api/sites/refinery-crude/summary").json()
    assert summary["net_value"] == 14 * 18000 - 6500
    assert summary["used"] == 1


def test_new_site_pack_is_checked_and_broken_references_are_named():
    pack = client.get("/api/sites/chemical-batch/pack").json()
    assert client.post("/api/check-pack", json={"text": json.dumps(pack)}).json()["ok"]
    pack["sensors"][0]["asset"] = "SP-999"
    out = client.post("/api/check-pack", json={"text": json.dumps(pack)}).json()
    assert not out["ok"] and "SP-999" in out["problems"][0]
    assert not client.post("/api/check-pack", json={"text": "not json"}).json()["ok"]
