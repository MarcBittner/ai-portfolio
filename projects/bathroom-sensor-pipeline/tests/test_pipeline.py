import base64
import hashlib
import os

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL in DATABASE_URL")


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from scanpipe.api import app

    with TestClient(app) as c:
        yield c


def chain(state):
    return {c["stage"]: c["value"] for c in state["chain"]}


def test_normal_hour_raises_each_signal_once(client):
    s = client.post("/api/run?minutes=60").json()
    assert sorted(a["signal"] for a in s["alerts"]) == ["constipation", "dehydration", "gi_bleeding", "uti_risk"]
    assert chain(s)["Warehouse rows"] == chain(s)["Uploads accepted"] > 0
    assert chain(s)["In care record"] == 4
    assert client.get("/health").json() == {"ok": True}


def test_offline_site_keeps_scans_then_replays_without_double_counting(client):
    client.post("/api/wifi?down=true")
    s = client.post("/api/run?minutes=60").json()
    held = chain(s)["Held on seats"]
    assert held > 0 and s["slo"]["seats_reporting"] == 16
    assert [i["title"] for i in s["incidents"] if not i["resolved"]] == ["8 seats silent at Harbor House"]
    client.post("/api/wifi?down=false")
    s = client.post("/api/run?minutes=15").json()
    assert chain(s)["Held on seats"] == 0 and chain(s)["Duplicates ignored"] >= held
    assert chain(s)["Warehouse rows"] == chain(s)["Uploads accepted"]
    assert not [i for i in s["incidents"] if not i["resolved"]]


def test_failing_care_record_dead_letters_then_replay_delivers_once(client):
    client.post("/api/ehr?broken=true")
    s = client.post("/api/run?minutes=60").json()
    assert chain(s)["Dead letters"] > 0
    client.post("/api/ehr?broken=false")
    client.post("/api/replay")
    s = client.post("/api/run?minutes=15").json()
    assert chain(s)["Dead letters"] == 0
    assert chain(s)["In care record"] == chain(s)["Care alerts"]


def test_bad_firmware_is_rolled_back_and_no_scan_is_lost(client):
    client.post("/api/release")
    s = client.post("/api/run?minutes=15").json()
    assert chain(s)["Uploads rejected"] > 0 and "rolled back" in s["release"]
    assert {d["firmware"] for d in s["devices"]} == {"2.4.1"}
    s = client.post("/api/run?minutes=30").json()
    assert chain(s)["Held on seats"] == 0
    assert not [i for i in s["incidents"] if not i["resolved"]]


def test_intake_checks_signature_and_checksum(client):
    from scanpipe import contracts

    features = {"specific_gravity": "1,019", "blood_index": 0.1, "turbidity": 0.2}
    image = contracts.scan_image(features)
    digest = hashlib.sha256(image).hexdigest()
    body = {"device_id": "MC-101", "seq": 900, "captured": 400, "features": features, "sha256": digest,
            "image_b64": base64.b64encode(image).decode(), "signature": contracts.sign("MC-101", 900, digest)}
    assert client.post("/api/intake", json=body).json() == {"outcome": "accepted"}
    assert client.post("/api/intake", json=body).json() == {"outcome": "duplicate"}
    assert client.post("/api/intake", json=body | {"signature": "0" * 64}).status_code == 401
    assert client.post("/api/intake", json=body | {"image_b64": base64.b64encode(b"x").decode()}).status_code == 422


def test_trace_and_acknowledge(client):
    s = client.post("/api/run?minutes=60").json()
    alert = next(a for a in s["alerts"] if a["signal"] == "gi_bleeding")
    t = client.get(f"/api/alerts/{alert['id']}/trace").json()
    assert t["image"].startswith("data:image/png") and t["message"]["resourceType"] == "Observation"
    assert [x["stage"] for x in t["steps"]][:2] == ["intake", "analysis"]
    s = client.post(f"/api/alerts/{alert['id']}/ack").json()
    assert next(a for a in s["alerts"] if a["id"] == alert["id"])["acked"]
    assert "scanpipe_care_alerts 4" in client.get("/metrics").text
