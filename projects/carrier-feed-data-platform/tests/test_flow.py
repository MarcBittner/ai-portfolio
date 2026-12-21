import pytest
from fastapi.testclient import TestClient

from cfp import api, data
from cfp.observe import ewma

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def run(name):
    return client.post("/api/run", json={"file": name}).json()


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_clean_eligibility_loads_and_builds_models():
    r = run("northwind_elig_20261215.txt")
    assert r["status"] == "success" and r["metrics"]["loaded"] == 50 and r["alerts"] == []
    assert [s["step"] for s in r["steps"]] == ["contract", "load", "models", "tests"]


def test_claims_with_unknown_members_fail_relationship_test_but_load():
    run("northwind_elig_20261215.txt")
    run("bluepeak_members_20261215.csv")
    r = run("summit_claims_20261215.csv")
    assert r["status"] == "warning" and r["failure"]["code"] == "model_test"
    checks = {x["coverage_check"]: x["claims"] for x in client.get("/api/mart").json()}
    assert checks["no_member"] == 3 and sum(checks.values()) == 240


def test_renamed_header_is_a_contract_failure_with_summary():
    r = run("bluepeak_members_20261216.csv")
    assert r["status"] == "failed" and r["failure"]["code"] == "header_mismatch" and r["alerts"] == []
    assert "member_number" in r["summary"] and r["metrics"]["loaded"] == 0


def test_bad_rows_over_threshold_hold_the_load():
    r = run("northwind_elig_20261216.txt")
    assert r["failure"]["code"] == "bad_rate" and r["metrics"]["loaded"] == 0 and r["metrics"]["rows"] == 17
    assert any(a["rule"] == "contract-bad-rate" for a in r["alerts"])


def test_truncated_file_raises_volume_alert():
    r = run("northwind_elig_20261217.txt")
    assert r["status"] == "success" and [a["rule"] for a in r["alerts"]] == ["volume-drop"]


def test_unlabelled_file_classifies_as_claims_and_cannot_run():
    c = client.post("/api/classify", json={"file": "partner_drop_8841.dat"}).json()
    assert c["kind"] == "claims"
    assert client.post("/api/run", json={"file": "partner_drop_8841.dat"}).status_code == 409


def test_every_feed_renders_infrastructure_from_config():
    for feed in data.FEEDS:
        i = client.get(f"/api/iac/{feed}").json()
        assert i["state_machine"]["StartAt"] == "ValidateContract" and feed in i["terraform"]


def test_model_order_respects_refs():
    m = client.get("/api/models").json()
    o = m["order"]
    assert o.index("stg_claims") < o.index("claims_enriched") < o.index("mart_load_summary")


def test_ewma_weights_recent_values():
    assert ewma([10, 10, 20]) == pytest.approx(13.0)
