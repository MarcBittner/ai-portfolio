from fastapi.testclient import TestClient

from dacm.api import app
from dacm.sim import Plan, best_plan, simulate

client = TestClient(app)


def test_big_bang_is_blocked_with_all_cloud_and_local_causes():
    r = simulate(Plan(4, 4, False, 0, 0))
    assert r["verdict"] == "blocked"
    causes = {g["cause"] for g in r["failure_groups"]}
    assert {"cloud_serves_v2_to_v1_reader", "local_pairing_v2_writer_v1_reader"} <= causes
    assert r["peak_broken_pct"] > 30


def test_adapter_removes_cloud_cause_but_not_local_pairing():
    r = simulate(Plan(4, 20, True, 0, 0))
    causes = {g["cause"] for g in r["failure_groups"]}
    assert "cloud_serves_v2_to_v1_reader" not in causes
    assert "local_pairing_v2_writer_v1_reader" in causes


def test_early_contract_breaks_remaining_v1_clients():
    r = simulate(Plan(4, 5, True, 2, 2))
    assert any(g["cause"] == "cloud_contracted_v1" for g in r["failure_groups"])


def test_best_plan_is_approved_and_deterministic():
    a, b = best_plan(), best_plan()
    assert a == b and a["verdict"] == "approved"
    assert a["plan"]["adapter"] and a["plan"]["ota_floor_week"] >= 1
    assert a["plan"]["contract_week"] >= a["earliest_safe_contract_week"]


def test_clamps_contract_before_write():
    assert simulate(Plan(8, 2, True))["plan"]["contract_week"] == 8


def test_api():
    assert client.get("/health").json()["status"] == "ok"
    assert client.post("/api/simulate", json={}).json()["verdict"] == "blocked"
    assert client.post("/api/simulate", json={"write_week": 99}).status_code == 422
    assert client.get("/api/plan").json()["verdict"] == "approved"
    assert client.get("/").status_code == 200
