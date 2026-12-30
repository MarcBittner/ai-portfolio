from fastapi.testclient import TestClient

from cutover.__main__ import main
from cutover.handover import gateway_config
from cutover.main import app
from cutover.report import report, suggest
from cutover.sample import SCENARIO
from cutover.schema import Scenario

client = TestClient(app)


def scenario(**change):
    return Scenario.model_validate({**SCENARIO, **change})


def tenant(result, name):
    return next(t for t in result["tenants"] if t["name"] == name)


def test_the_sample_fails_its_drill_and_the_suggested_fix_passes():
    before = report(scenario())
    assert not before["go"]
    fix = suggest(scenario())
    after = report(Scenario.model_validate(fix["scenario"]))
    assert fix["changes"] and fix["passes"] and after["go"]


def test_every_request_is_accounted_for():
    for t in report(scenario())["tenants"]:
        turned_away = t["rate_limited"] + t["over_budget"] + t["no_capacity"]
        assert abs(t["requests"] * t["served_pct"] / 100 + turned_away - t["requests"]) <= t["requests"] * 0.001 + 3


def test_restricted_tenant_reaches_the_outside_pool_only_with_the_boundary_off():
    kept, leaked = report(scenario()), report(scenario(enforce_data_boundary=False))
    assert tenant(kept, "claims-review")["external_requests"] == 0
    assert tenant(leaked, "claims-review")["external_requests"] > 0
    assert not leaked["checks"][-1]["ok"]
    claims = [line for line in gateway_config(scenario()).split("model_name: ") if line.startswith("claims-review")]
    assert claims and not any("OUTSIDE" in block.split("router_settings")[0] for block in claims)


def test_budget_stops_a_tenant():
    tenants = [dict(t) for t in SCENARIO["tenants"]]
    tenants[2]["hour_token_budget"] = 1_000_000
    result = tenant(report(scenario(tenants=tenants)), "code-helper")
    assert result["over_budget"] > 0 and result["tokens_m"] <= 1.0


def test_api_and_command_line(tmp_path):
    body = client.post("/api/drill", json=SCENARIO).json()
    assert set(body["files"]) == {"gateway.yaml", "keys.sh", "autoscaling.yaml", "RUNBOOK.md"}
    bad = {**SCENARIO, "drill": {**SCENARIO["drill"], "pool": "nowhere"}}
    assert client.post("/api/drill", json=bad).status_code == 422
    assert main(["--out", str(tmp_path)]) == 1 and (tmp_path / "RUNBOOK.md").exists()
