import io
import json
import socket

import pytest
import yaml
from fastapi.testclient import TestClient

from goldenpath import slo_gate, telemetry
from goldenpath.api import app
from goldenpath.platform import Platform
from goldenpath.templates import REQUIRED_JOBS, render


@pytest.fixture
def platform():
    return Platform()


def failed(platform, name):
    return [c["check"] for c in platform.view(name)["checks"] if not c["ok"]]


def test_healthy_service_promotes(platform):
    platform.promote("claims-intake-api")
    view = platform.view("claims-intake-api")
    assert (view["live"], view["staged"], view["previous"]) == ("2.15.0", None, "2.14.0")


def test_drift_blocks_until_terraform_is_applied(platform):
    assert failed(platform, "eligibility-lookup") == ["Production matches the Terraform template"]
    with pytest.raises(ValueError):
        platform.promote("eligibility-lookup")
    platform.reconcile("eligibility-lookup")
    platform.promote("eligibility-lookup")


def test_spent_budget_blocks_promotion(platform):
    assert failed(platform, "document-upload") == ["Error budget at least 25%"]


def test_both_monitors_fire_and_rollback_quiets_them(platform):
    assert [a["firing"] for a in platform.view("notice-delivery")["alerts"]] == [True, True]
    platform.roll_back("notice-delivery")
    view = platform.view("notice-delivery")
    assert view["live"] == "1.8.2" and not any(a["firing"] for a in view["alerts"])


def test_failing_release_pages(platform):
    platform.fail_release("claims-intake-api")
    assert platform.view("claims-intake-api")["alerts"][0]["firing"]
    assert platform.view("claims-intake-api")["status"] == "blocked"


def test_new_service_waits_for_its_pipeline(platform):
    platform.add("payment-status-api", "payments", 99.9, 300)
    assert failed(platform, "payment-status-api") == ["GitLab pipeline jobs passed"]
    platform.run_pipeline("payment-status-api")
    platform.promote("payment-status-api")


def test_generated_pipeline_gates_production():
    files = render("payment-status-api", "payments", 99.9, 300)
    pipeline = yaml.safe_load(files[".gitlab-ci.yml"])
    assert pipeline["deploy_production"]["needs"] == ["deploy_staging", "slo_gate"]
    assert pipeline["deploy_production"]["rules"][0]["when"] == "manual"
    included = {"sast", "secret_detection"}
    assert set(REQUIRED_JOBS) - included <= set(pipeline)
    assert 'name                = "payment-status-api"' in files["main.tf"]
    assert "datadog_service_level_objective" in files["modules/observability/main.tf"]


@pytest.mark.parametrize(("sli", "code"), [(99.99, 0), (99.9, 1)])
def test_slo_gate_script_reads_datadog_history(sli, code):
    seen = {}

    def opener(request, timeout):
        seen["url"] = request.full_url
        return io.BytesIO(json.dumps({"data": {"overall": {"sli_value": sli}}}).encode())

    env = {"DD_API_KEY": "k", "DD_APP_KEY": "a", "SLO_ID": "abc", "SLO_TARGET": "99.9"}
    assert slo_gate.main(env, opener, now=3_000_000) == code
    assert seen["url"].startswith("https://api.ddog-gov.com/api/v1/slo/abc/history?from_ts=408000")


def test_first_release_has_no_slo_to_read():
    assert slo_gate.main({}) == 0


def test_telemetry_sends_unified_tags():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
        server.bind(("127.0.0.1", 0))
        server.settimeout(2)
        telemetry.emit(503, 0.25, {"DD_AGENT_HOST": "127.0.0.1", "DD_ENV": "prod",
                                   "DD_DOGSTATSD_PORT": str(server.getsockname()[1])})
        packet = server.recv(1024).decode()
    assert "env:prod,service:golden-path,version:1.0.0,status:5xx" in packet


def test_api_refuses_and_creates():
    client = TestClient(app)
    client.post("/api/reset")
    refused = client.post("/api/services/eligibility-lookup/promote")
    assert refused.status_code == 409 and "Terraform template" in refused.json()["detail"]
    body = {"name": "payment-status-api", "team": "payments", "target": 99.9, "latency_ms": 300}
    assert client.post("/api/services", json=body).status_code == 200
    assert client.post("/api/services", json=body).status_code == 409
    assert client.post("/api/services", json={**body, "name": 'x" y'}).status_code == 422
    assert client.get("/api/services/nope/files").status_code == 404
    assert client.get("/").status_code == 200
