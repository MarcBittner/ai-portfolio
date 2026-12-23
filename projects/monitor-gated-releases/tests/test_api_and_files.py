import re
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from releasegate.api import create_app
from releasegate.catalog import ENVS, MONITORS, SERVICES
from releasegate.emit import terraform

ROOT = Path(__file__).parent.parent


def test_api_promotes_refuses_and_resets():
    client = TestClient(create_app())
    assert client.get("/health").json() == {"status": "ok"}
    assert "Release gate" in client.get("/").text
    body = {"service": "checkout-payments", "env": "prod", "approver": "Sam", "traffic": "peak"}
    assert client.post("/api/promote", json=body).json()["result"]["ok"] is False
    refused = client.post("/api/promote", json={**body, "service": "call-routing"})
    assert refused.status_code == 409 and "restore" in refused.json()["detail"]
    assert client.post("/api/reset").json()["incidents"] == []


def test_committed_terraform_matches_the_catalogue():
    text = terraform()
    assert (ROOT / "terraform" / "monitors.tf").read_text() == text
    names = re.findall(r'resource "datadog_monitor" "(\w+)"', text)
    assert len(set(names)) == len(SERVICES) * len(ENVS) * len(MONITORS)


def test_pipeline_promotes_in_order_with_a_gate_and_rollback():
    text = (ROOT / "azure-pipelines.yml").read_text()
    pipeline = yaml.safe_load(text)
    assert "&" not in re.sub(r"&&", "", text)
    assert pipeline["parameters"][0]["values"] == list(SERVICES)
    loop = pipeline["stages"][1]["${{ each env in split('dev,test,prod', ',') }}"]
    job = loop[0]["jobs"][0]
    steps = job["strategy"]["runOnce"]["deploy"]["steps"]
    assert "scripts/gate.py" in steps[2]["script"]
    assert steps[3]["condition"] == "failed()" and "last-good.json" in steps[3]["script"]
    assert client_pipeline() == text


def client_pipeline():
    return TestClient(create_app()).get("/api/pipeline.yml").text
