import pytest
from fastapi.testclient import TestClient

from lzdesk import api, landing, samples, standards

client = TestClient(api.app)


def rules(src, root=False):
    return {f.rule for f in standards.lint(src, root)}


def test_bad_module_hits_every_error_class():
    assert {"IAC001", "IAC002", "IAC003", "IAC005", "IAC006", "IAC007", "IAC008", "IAC009"} <= rules(samples.BAD_MODULE)


def test_good_module_passes_gate():
    r = standards.report(samples.GOOD_MODULE)
    assert r["gate"] == "pass" and r["findings"] == []


def test_findings_carry_line_numbers():
    f = next(f for f in standards.lint(samples.BAD_MODULE) if f.rule == "IAC006")
    assert samples.BAD_MODULE.splitlines()[f.line - 1].startswith("resource")


def test_root_without_backend_is_blocked():
    assert "IAC004" in rules(samples.GOOD_MODULE, root=True)
    assert "IAC004" not in rules(samples.GOOD_MODULE)


def test_local_module_source_needs_no_pin():
    src = 'module "x" {\n  source = "./child"\n}\n'
    assert "IAC007" not in rules(src)


def test_egress_world_open_is_not_flagged():
    src = 'resource "aws_security_group" "e" {\n  tags = var.tags\n  egress {\n    cidr_blocks = ["0.0.0.0/0"]\n  }\n}\n'
    assert "IAC009" not in rules(src)


def test_aws_key_literal_anywhere():
    assert "IAC006" in rules("# AKIAABCDEFGHIJKLMNOP\n")


def test_scan_blocks_the_two_broken_modules():
    s = samples.scan()
    assert s["blocked"] == 2
    assert s["domains"]["Cloud foundations"]["passing"] == 1


@pytest.mark.parametrize("cloud,regions", [("aws", ["us-east-1", "us-west-2"]), ("azure", ["eastus2"])])
def test_generated_terraform_passes_own_gate(cloud, regions):
    p = landing.plan(cloud, "payments", regions, ["prod", "dev", "sandbox"], "10.64.0.0/16")
    assert p["standards_check"]["gate"] == "pass"
    assert p["network"]["checks"]["no_overlap"]


def test_cidr_capacity_error():
    with pytest.raises(landing.PlanError):
        landing.plan("aws", "payments", ["us-east-1"], ["prod", "dev"], "10.64.0.0/22")


@pytest.mark.parametrize("cidr", ["8.8.0.0/16", "10.0.0.5/16", "10.0.0.0/24"])
def test_bad_base_cidr_rejected(cidr):
    with pytest.raises(landing.PlanError):
        landing.plan("aws", "payments", ["us-east-1"], ["prod"], cidr)


def test_api_roundtrip():
    assert client.get("/health").json()["status"] == "ok"
    assert "IaC standards" in client.get("/").text
    r = client.post("/api/plan", json={"cloud": "aws", "regions": ["mars-1"]})
    assert r.status_code == 422
    r = client.post("/api/lint", json={"source": samples.BAD_MODULE})
    assert r.json()["gate"] == "block"
    assert client.get("/api/domains").json()["blocked"] == 2
