import copy

from fastapi.testclient import TestClient

from carerollout.main import app

client = TestClient(app)


def sample() -> dict:
    return client.get("/api/sample").json()


def plan(**change) -> dict:
    s = sample()
    body = {"processes": s["processes"], "systems": s["systems"], "rate": 32, "fee": 40000, **change}
    r = client.post("/api/plan", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def waves(p: dict) -> dict:
    return {r["id"]: r["wave"] for r in p["rows"]}


def test_patient_data_without_agreement_blocks():
    assert waves(plan())["reminders"] == "blocked"
    systems = copy.deepcopy(sample()["systems"])
    next(s for s in systems if s["id"] == "chat")["baa"] = True
    assert waves(plan(systems=systems))["reminders"] == "now"


def test_no_api_waits_and_small_saving_is_skipped():
    w = waves(plan())
    assert w["priorauth"] == "next" and w["eligibility"] == "now"
    small = [{**sample()["processes"][0], "cases": 10}]
    assert waves(plan(processes=small))["eligibility"] == "skip"


def test_hours_take_off_checking_time_and_payback_uses_first_wave_only():
    p = plan()
    row = next(r for r in p["rows"] if r["id"] == "eligibility")
    assert row["hours"] == round(3200 * 0.85 * 6.5 / 60, 1)
    assert p["monthly_value"] == sum(r["value"] for r in p["rows"] if r["wave"] == "now")
    assert p["payback_months"] == round(40000 / p["monthly_value"], 1)
    assert "Phase 1" in p["proposal"]


def test_nothing_ready_has_no_payback():
    p = plan(processes=[])
    assert p["payback_months"] is None and "nothing is ready" in p["proposal"]


def check(sample_cases, target=90.0):
    return client.post("/api/check", json={"sample": sample_cases, "target": target, "hours": 100}).json()


def test_a_wrong_covered_answer_holds_even_when_accuracy_passes():
    got = check(sample()["sample"])
    assert got["accuracy"] == 90.0 and got["verdict"] == "hold" and got["harmful"] == ["E-106", "E-114"]
    assert got["hours_to_report"] == 0


def test_under_target_stops_and_clean_sample_widens():
    assert check(sample()["sample"], 95)["verdict"] == "stop"
    clean = [{**c, "agent": c["record"]} for c in sample()["sample"]]
    got = check(clean)
    assert got["verdict"] == "widen" and got["hours_to_report"] == 100


def test_bad_input_names_the_field():
    s = sample()
    s["processes"][0]["minutes"] = 0
    r = client.post("/api/plan", json={"processes": s["processes"], "systems": s["systems"], "rate": 32, "fee": 1})
    assert r.status_code == 422 and "minutes" in r.json()["detail"][0]
