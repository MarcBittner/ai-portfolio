import pytest
from fastapi.testclient import TestClient

from releasegate import compliance, drift, rollout
from releasegate.api import app
from releasegate.estate import IDS

client = TestClient(app)


def test_no_injection_is_clean():
    d = drift.check([])
    assert d["clean"] and d["findings"] == []


def test_all_injections_found_and_sorted_by_severity():
    d = drift.check(IDS)
    assert {f["id"] for f in d["findings"]} == set(IDS)
    sev = [f["severity"] for f in d["findings"]]
    assert sev == sorted(sev, key=lambda s: {"high": 0, "medium": 1, "low": 2}[s])
    assert d["findings"][0]["id"] in {"ssh-open", "backup-short"}


def test_unmanaged_resource_is_import_and_scale_is_codify():
    by = {f["id"]: f for f in drift.check(IDS)["findings"]}
    assert by["orphan-bucket"]["kind"] == "unmanaged" and by["orphan-bucket"]["action"] == "import"
    assert by["nodes-scaled"]["action"] == "codify"
    assert "do not apply" in by["nodes-scaled"]["plan"]
    assert "terraform import" in by["orphan-bucket"]["plan"]


def test_unknown_drift_id_rejected():
    with pytest.raises(drift.DriftError):
        drift.check(["nope"])


def test_clean_canary_promotes_through_all_steps():
    r = rollout.run("canary", "clean")
    assert r["outcome"] == "promoted" and r["reached"] == 100
    assert [t["green_share"] for t in r["timeline"]] == [5, 25, 50, 100]


def test_error_spike_rolls_back_at_25_and_returns_traffic():
    r = rollout.run("canary", "errors")
    assert r["outcome"] == "rolled-back" and r["blast_radius_pct"] == 25
    assert r["timeline"][-1]["green_share"] == 0


def test_latency_regression_caught_at_50():
    r = rollout.run("canary", "latency")
    assert r["outcome"] == "rolled-back" and r["blast_radius_pct"] == 50


def test_small_sample_does_not_trigger_rollback_but_is_flagged():
    r = rollout.run("canary", "slow-leak")
    assert r["outcome"] == "promoted" and "warning" in r


def test_schema_runbook_says_forward_fix():
    r = rollout.run("canary", "schema")
    assert any("forward fix" in s for s in r["runbook"])


def test_bluegreen_exposes_all_traffic_before_rollback():
    r = rollout.run("bluegreen", "errors")
    assert r["outcome"] == "rolled-back" and r["blast_radius_pct"] == 100
    assert "blue_weight" in r["manifest"]


def test_canary_exposes_fewer_users_than_bluegreen():
    assert rollout.run("canary", "errors")["exposed_requests"] > 0
    assert rollout.run("canary", "errors")["blast_radius_pct"] < rollout.run("bluegreen", "errors")["blast_radius_pct"]


def test_deterministic():
    assert rollout.run("canary", "errors") == rollout.run("canary", "errors")


def test_rollout_unknown_inputs():
    with pytest.raises(rollout.RolloutError):
        rollout.run("rolling", "clean")
    with pytest.raises(rollout.RolloutError):
        rollout.run("canary", "x")


def test_api():
    assert client.get("/health").status_code == 200
    assert "Terraform" in client.get("/").text
    assert client.get("/api/estate").json()["default_active"] == IDS
    assert client.post("/api/drift", json={"active": IDS}).json()["findings"]
    assert client.post("/api/rollout", json={"strategy": "canary", "scenario": "errors"}).json()["outcome"] == "rolled-back"
    assert client.post("/api/drift", json={"active": ["zz"]}).status_code == 400
    assert client.post("/api/rollout", json={"strategy": "a", "scenario": "b"}).status_code == 400


def test_clean_change_passes_every_stage():
    r = compliance.run("clean")
    assert not r["blocked"] and all(s["ok"] for s in r["stages"])


def test_each_failure_blocks_and_names_controls():
    for k, sc in compliance.SCENARIOS.items():
        r = compliance.run(k)
        assert r["blocked"] == bool(sc["fail"])
        assert {s["id"] for s in r["stages"] if not s["ok"]} == set(sc["fail"])
        assert all(s["controls"] and s["fix"] for s in r["stages"] if not s["ok"])


def test_ai_written_change_gets_same_gates():
    ids = {s["id"] for s in compliance.run("ai-code")["stages"] if not s["ok"]}
    assert ids == {"secrets", "review"}


def test_pipeline_api():
    assert client.post("/api/pipeline", json={"scenario": "public-db"}).json()["blocked"]
    assert client.post("/api/pipeline", json={"scenario": "zz"}).status_code == 400
    assert "public-db" in client.get("/api/estate").json()["pipeline_scenarios"]
