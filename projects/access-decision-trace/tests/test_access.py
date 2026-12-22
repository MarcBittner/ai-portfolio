import pytest
from fastapi.testclient import TestClient

from accesstrace import appcontrol, data, detections, policy
from accesstrace.api import app

client = TestClient(app)


@pytest.mark.parametrize("signin,decision,failed", [
    ("s1", "ALLOW", []),
    ("s2", "DENY", ["sensor"]),
    ("s3", "STEP UP", ["os"]),
    ("s4", "DENY", ["detection"]),
    ("s5", "DENY", ["registered"]),
    ("s6", "DENY", ["group", "factor"]),
])
def test_decisions(signin, decision, failed):
    result = policy.decide(signin)
    assert result["decision"] == decision
    assert result["audit"]["failed_checks"] == failed


def test_fixing_every_failure_allows():
    for signin in data.SIGNINS:
        failed = policy.decide(signin["id"])["audit"]["failed_checks"]
        assert policy.decide(signin["id"], set(failed))["decision"] == "ALLOW"


def test_step_up_never_hides_a_deny():
    assert policy.decide("s6", {"group"})["decision"] == "STEP UP"
    assert policy.decide("s6", {"factor"})["decision"] == "DENY"


def test_block_refused_while_work_would_break():
    assert client.post("/api/appcontrol/field/block").status_code == 409
    rules = ["publisher:Lumen Test Instruments", "hash:ont-provision.ps1"]
    response = client.post("/api/appcontrol/field/block", params={"allow": rules})
    assert response.status_code == 200
    assert response.json()["default"] == "deny"


def test_block_refused_when_an_unwanted_program_is_allowed():
    with pytest.raises(ValueError, match="remote-desk-free.exe"):
        appcontrol.policy_document("support", {"publisher:Lumen Test Instruments", "hash:ont-provision.ps1", "publisher:QuickReach Ltd"})


def test_three_detections_and_no_false_hit_for_one_denied_push():
    hits = detections.evaluate()["hits"]
    assert sorted((h["rule"], h["user"]) for h in hits) == [
        ("detection_then_signin", "sam.webb"), ("push_fatigue", "dana.cole"), ("sensor_degraded_signin", "luis.ortega")]


def test_four_denied_pushes_do_not_fire():
    events = [e for e in data.EVENTS if not (e["event"] == "push_denied" and e["ts"] in ("09:01", "09:02"))]
    assert "push_fatigue" not in {h["rule"] for h in detections.evaluate(events)["hits"]}


def test_pages_and_unknown_ids():
    assert client.get("/").status_code == 200
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/signins/nope").status_code == 404
    assert client.get("/api/appcontrol/nope").status_code == 404
