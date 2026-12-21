import pytest
from fastapi.testclient import TestClient

from fleetdesk import triage
from fleetdesk.api import app
from fleetdesk.desk import DESK
from fleetdesk.incidents import INCIDENTS

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    DESK.reset()


def test_each_incident_ranks_its_planted_cause_first():
    want = {"INC-101": "ib-link-flap", "INC-102": "lustre-evict", "INC-103": "imagefs-full",
            "INC-104": "gpu-row-remap", "INC-105": "cert-rotate"}
    for inc in INCIDENTS:
        assert triage.rank(inc["signals"])[0]["id"] == want[inc["id"]]


def test_runner_up_is_ruled_out_by_missing_signals():
    ranked = triage.rank(INCIDENTS[1]["signals"])
    assert ranked[0]["score"] > 2 * ranked[1]["score"]
    assert "lustre_evicted" in ranked[0]["matched"]


def test_drain_is_refused_while_other_nodes_are_out_then_allowed():
    client.post("/api/incidents/INC-101/apply", json={"step": "requeue"})
    r = client.post("/api/incidents/INC-101/apply", json={"step": "drain"})
    assert r.status_code == 409 and "slurm-h100-05" in r.json()["detail"]
    client.post("/api/incidents/INC-102/apply", json={"step": "remount"})
    client.post("/api/incidents/INC-102/apply", json={"step": "resume"})
    assert client.post("/api/incidents/INC-101/apply", json={"step": "drain"}).status_code == 200


def test_step_order_is_enforced():
    r = client.post("/api/incidents/INC-101/apply", json={"step": "drain"})
    assert r.status_code == 409 and "requeue" in r.json()["detail"]


def test_node_states_follow_applied_steps():
    for s in ("remount", "resume"):
        client.post("/api/incidents/INC-102/apply", json={"step": s})
    states = {n["id"]: n["state"] for n in client.get("/api/fleet").json()["nodes"]}
    assert states["slurm-h100-05"] == "idle"
    assert client.get("/api/incidents/INC-102").json()["status"] == "resolved"


def test_customer_note_waits_for_resolution_wording():
    before = client.get("/api/incidents/INC-103/customer-note").json()
    assert before["status"] == "open" and "Our engineers are working on it now" in before["text"]
    for s in ("cordon", "prune", "gc", "uncordon"):
        assert client.post("/api/incidents/INC-103/apply", json={"step": s}).status_code == 200
    after = client.get("/api/incidents/INC-103/customer-note").json()
    assert after["status"] == "resolved" and "back to normal" in after["text"]


def test_unknown_ids_404():
    assert client.get("/api/incidents/INC-999").status_code == 404
    assert client.post("/api/incidents/INC-101/apply", json={"step": "nope"}).status_code == 404


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "Fleet incident desk" in client.get("/").text
