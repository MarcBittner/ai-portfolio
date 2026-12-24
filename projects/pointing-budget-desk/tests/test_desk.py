import math

import pytest
from fastapi.testclient import TestClient

from pbd import model, requirements
from pbd.api import app

client = TestClient(app)
REV_B = {p["key"]: p["proposed"] for p in model.ICD}
FIX = {"fsm": "500hz", "isolator": "passive", "mount": "lowcte"}


def failing(case: dict) -> set[str]:
    rows = client.post("/api/evaluate", json=case).json()["requirements"]
    return {r["id"] for r in rows if r["status"] == "FAIL" and "value" in r}


def test_baseline_passes():
    assert failing({}) == set()


def test_bus_revision_breaks_pointing_jitter_and_drift():
    assert failing({"icd": REV_B}) == {"SYS-01", "SUB-TRK-02", "SUB-STR-01"}


def test_design_changes_close_the_revision():
    assert failing({"icd": REV_B, "design": FIX}) == set()


def test_hardware_results_reopen_latency_and_the_faster_processor_closes_it():
    assert failing({"icd": REV_B, "design": FIX, "hil": True}) == {"SUB-TRK-01"}
    assert failing({"icd": REV_B, "design": {**FIX, "processor": "gpu"}, "hil": True}) == set()


def test_total_is_bias_plus_three_sigma():
    b = model.pointing_budget(model.default_design(), model.baseline_icd(), 20, 150)
    bias = sum(t["urad"] for t in b["terms"] if t["kind"] == "bias")
    rss = math.sqrt(sum(t["urad"] ** 2 for t in b["terms"] if t["kind"] == "random"))
    assert b["total_3s"] == pytest.approx(bias + 3 * rss)


def test_bigger_aperture_reaches_further_and_costs_mass():
    small, large = model.default_design(), {**model.default_design(), "aperture": "20cm"}
    assert model.detection_range_km(large) > model.detection_range_km(small)
    assert model.mass_power(large)["mass_kg"] > model.mass_power(small)["mass_kg"]


def test_mission_requirement_rolls_up_from_children():
    rows = requirements.check(model.default_design(), REV_B, 20, 150)
    assert rows[0]["id"] == "MIS-01" and rows[0]["status"] == "FAIL"


def test_review_note_states_the_decision():
    assert "DO NOT ACCEPT" in client.post("/api/review-note", json={"icd": REV_B}).text
    assert "ACCEPT with the design changes below" in client.post("/api/review-note", json={"icd": REV_B, "design": FIX}).text


@pytest.mark.parametrize("case", [{"range_km": 0}, {"icd": {"jitter_urad": 9999}}, {"design": {"fsm": "9000hz"}}])
def test_bad_values_are_refused(case):
    assert client.post("/api/evaluate", json=case).status_code == 422


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Pointing budget desk" in client.get("/").text
