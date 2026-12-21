from fastapi.testclient import TestClient

from cutover import api, cutover, shadow, sim, standards

client = TestClient(api.app)


def test_clean_cutover_reaches_full_with_no_customer_errors():
    r = cutover.simulate(False)
    assert r["final_stage"] == "full" and r["customer_errors"] == 0
    assert all(s["mismatches"] == 0 for s in r["stages"])


def test_bug_in_canary_rolls_back_before_half_traffic():
    r = cutover.simulate(True)
    assert r["stages"][-1]["action"].startswith("rollback")
    assert [s["stage"] for s in r["stages"]][-1] == "canary"
    assert r["final_stage"] != "full"


def test_model_beats_rules_on_baseline_and_is_promoted():
    r = shadow.run(0.0)
    assert r["model"]["accuracy"] > r["rules"]["accuracy"]
    assert r["decision"] == "promote model"


def test_fuel_shift_trips_drift_gate_and_holds():
    r = shadow.run(1.5)
    assert r["drift_psi"]["fuel_idx"] > shadow.GATES["psi_max"]
    assert r["decision"].startswith("hold")


def test_psi_zero_on_identical():
    v = [float(i) for i in range(100)]
    assert sim.psi(v, v) < 1e-6


def test_standards_gaps_listed():
    assert standards.check(standards.SQUADS["rating-squad"])["pass"]
    p = standards.check(standards.SQUADS["payments-squad"])
    assert not p["pass"] and p["met"] == 1


def test_api_routes():
    assert client.get("/health").status_code == 200
    assert client.post("/api/shadow", json={"fuel_shift": 9}).status_code == 422
    assert client.post("/api/cutover", json={}).json()["final_stage"] == "full"
    assert client.get("/api/standards").json()["squads"]["payments-squad"]["pass"] is False
