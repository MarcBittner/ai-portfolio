import pytest
from fastapi.testclient import TestClient

from benchgate.access import AuditLog
from benchgate.api import create_app
from benchgate.build import Builder
from benchgate.pipeline import run_pipeline


@pytest.fixture(scope="module")
def builder():
    return Builder()


@pytest.mark.parametrize(
    "change,passes,reason",
    [
        ("main", True, ""),
        ("throttle", False, "peak motor current"),
        ("windup", False, "Fouled prop freed"),
        ("quiet", False, "time to settle"),
        ("frame", False, "mission computer"),
        ("battery", True, ""),
    ],
)
def test_gate_verdict(builder, change, passes, reason):
    result = run_pipeline(builder, change)
    assert result["passed"] is passes
    assert reason in " ".join(result["reasons"])


def test_only_affected_targets_rebuild(builder):
    run_pipeline(builder, "main")
    rebuilt = {b["target"] for b in run_pipeline(builder, "battery")["builds"] if not b["cached"]}
    assert rebuilt <= {"battery_mgmt"}
    assert all(b["cached"] for b in run_pipeline(builder, "main")["builds"])


def test_out_of_range_setting_is_rejected(builder):
    with pytest.raises(ValueError):
        run_pipeline(builder, "main", {"KP": 5.0})


def test_release_needs_a_second_us_person_and_controlled_files_are_restricted():
    client = TestClient(create_app())
    run = client.post("/api/runs", json={"user": "firmware", "change": "main"}).json()
    base = f"/api/runs/{run['id']}"
    assert client.post(f"{base}/release", json={"user": "firmware"}).status_code == 403
    assert client.get(f"{base}/artifacts/motor_ctrl?user=contractor").status_code == 403
    assert client.get(f"{base}/artifacts/battery_mgmt?user=contractor").status_code == 200
    assert client.get(f"{base}/artifacts/motor_ctrl?user=nobody").status_code == 403
    signed = client.post(f"{base}/release", json={"user": "test"}).json()
    assert len(signed["release"]["signature"]) == 64
    own = client.post("/api/runs", json={"user": "test", "change": "main"}).json()
    assert client.post(f"/api/runs/{own['id']}/release", json={"user": "test"}).status_code == 409
    bad = client.post("/api/runs", json={"user": "firmware", "change": "windup"}).json()
    assert client.post(f"/api/runs/{bad['id']}/release", json={"user": "test"}).status_code == 409
    assert client.get("/api/state").json()["audit_intact"]


def test_edited_audit_entry_breaks_the_chain():
    log = AuditLog()
    log.add("test", "approve", False, "one")
    log.add("test", "approve", True, "two")
    log.entries[0]["allowed"] = True
    assert not log.intact()
