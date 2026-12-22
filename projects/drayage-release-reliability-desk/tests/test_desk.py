import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from drayrel import core
from drayrel.app import app

ROOT = Path(__file__).parents[1]
client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset", json={})


def post(path, body=None):
    return client.post(path, json=body or {})


def release(state, rid):
    return next(r for r in state["releases"] if r["id"] == rid)


def failed_gates(rid):
    state = post(f"/api/releases/{rid}/check").json()
    return [g["name"] for g in release(state, rid)["gates"] if not g["ok"]]


@pytest.mark.parametrize("rid,blocked", [("R-481", ["Image scan"]), ("R-482", ["Secrets"]), ("R-483", []),
                                         ("R-484", ["Error budget"]), ("R-485", [])])
def test_each_release_is_stopped_by_its_own_fault(rid, blocked):
    assert failed_gates(rid) == blocked


def test_blocked_or_unchecked_release_cannot_deploy():
    assert post("/api/releases/R-483/deploy").status_code == 409
    failed_gates("R-482")
    assert post("/api/releases/R-482/deploy").status_code == 409
    assert post("/api/releases/R-999/check").status_code == 404


def test_bad_canary_rolls_back_opens_incident_and_pages():
    failed_gates("R-483")
    state = post("/api/releases/R-483/deploy").json()
    assert release(state, "R-483")["status"] == "rolled back"
    assert state["services"][0]["alert"] == "page"
    assert post("/api/incidents/INC-1/close", {"note": "short"}).status_code == 409
    closed = post("/api/incidents/INC-1/close", {"note": "Missing index on appointments; added"}).json()
    assert not closed["incidents"][0]["open"]
    assert post("/api/releases/R-483/check").status_code == 409


def test_reliability_fix_ships_and_lowers_burn():
    before = client.get("/api/state").json()["services"][2]
    failed_gates("R-485")
    after = post("/api/releases/R-485/deploy").json()["services"][2]
    assert before["alert"] == "ticket" and after["alert"] == "ok"
    assert after["budget_left"] < 0


def test_drill_targets():
    warm = post("/api/drill", {"replica_lag_s": 40, "standby_warm": True}).json()["drills"][-1]
    cold = post("/api/drill", {"replica_lag_s": 660, "standby_warm": False}).json()["drills"][-1]
    assert (warm["rto_ok"], warm["rpo_ok"], cold["rto_ok"], cold["rpo_ok"]) == (True, True, False, False)


def test_evidence_metrics_and_page():
    failed_gates("R-481")
    assert client.get("/api/evidence").json()[0]["control"] == "SOC 2 CC7.1"
    assert 'slo_burn_rate_1h{service="load-tender-api"}' in client.get("/metrics").text
    assert client.get("/").status_code == client.get("/static/app.js").status_code == 200
    assert client.get("/health").json() == {"status": "ok"}


def test_policy_gate_catches_unsafe_manifest():
    manifests = core.rendered("R-483")
    spec = manifests["Deployment"]["spec"]
    spec["replicas"] = 1
    spec["template"]["spec"]["containers"][0]["image"] = "app:latest"
    ok, detail = core.policy_gate(manifests)
    assert not ok and "replicas" in detail and "digest" in detail


def test_alert_rules_match_code():
    rules = yaml.safe_load((ROOT / "deploy/prometheus/alerts.yml").read_text())["groups"][0]["rules"]
    assert [float(x) for x in re.findall(r"> ([\d.]+)", rules[0]["expr"])] == [core.PAGE_1H, core.PAGE_6H]
    assert f"> {core.TICKET_6H:g}" in rules[1]["expr"]


def test_rendered_manifests_match_release_values():
    for f in (ROOT / "deploy/releases").glob("*.yaml"):
        values = yaml.safe_load(f.read_text())
        image = core.rendered(f.stem)["Deployment"]["spec"]["template"]["spec"]["containers"][0]["image"]
        assert image.endswith(f"{values['service']}:{values['tag']}@{values['digest']}")


@pytest.mark.skipif(not shutil.which("helm"), reason="helm not installed")
def test_rendered_manifests_are_current(tmp_path):
    subprocess.run(["sh", str(ROOT / "deploy/render.sh"), str(tmp_path)], check=True)
    for f in tmp_path.iterdir():
        assert f.read_text() == (ROOT / "src/drayrel/rendered" / f.name).read_text()
