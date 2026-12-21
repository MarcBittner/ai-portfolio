import pytest
from fastapi.testclient import TestClient

from pocdesk import discovery, plan, tradestudy
from pocdesk.api import app
from pocdesk.samples import SAMPLES

RADAR = SAMPLES[0]["notes"]


def test_parse_extracts_constraints():
    c = discovery.parse(RADAR)["constraints"]
    assert c["latency_ms"] == 8 and c["power_w"] == 30 and c["weeks"] == 10
    assert c["air_gapped"] and c["certification"] == "DO-178C" and c["source_language"] == "MATLAB"


def test_thin_notes_become_questions():
    d = discovery.parse("They have some legacy signal code and want it faster on new hardware, and are open to ideas.")
    assert len(d["open_questions"]) >= 5 and d["constraints"]["latency_ms"] is None


def test_too_short_rejected():
    with pytest.raises(discovery.DiscoveryError):
        discovery.parse("fast please")


def test_air_gapped_rules_out_offload():
    c = discovery.parse(RADAR)["constraints"]
    ids = {r["id"]: r["verdict"] for r in tradestudy.run(c, discovery.parse(RADAR)["weights"])["ranked"]}
    assert ids["ground-offload"] == "infeasible"


def test_certification_forces_a_spike_on_uncertified_path():
    p = plan.build(RADAR)
    gpu = next(r for r in p["study"]["ranked"] if r["id"] == "gpu-generated")
    assert gpu["verdict"] in {"spike", "infeasible"} and "DO-178C" in " ".join(gpu["reasons"])


def test_plan_success_criteria_carry_the_customer_limits():
    p = plan.build(RADAR)["poc"]
    text = " ".join(p["success_criteria"])
    assert "8 ms" in text and "30 W" in text and "DO-178C" in text
    assert p["weeks"] <= 10


def test_weights_can_flip_the_recommendation():
    base = plan.build(RADAR)["study"]
    heavy = plan.build(RADAR, {"schedule": 8, "cost": 8, "latency": 1, "assurance": 1, "power": 1})["study"]
    assert base["recommended"] == "fpga-hls" and heavy["recommended"] == "gpu-generated"


def test_everything_infeasible_is_an_error():
    notes = "Must finish within 0.1 ms under 1 W, air-gapped, sponsor signs off in 2 weeks, source in MATLAB. This is an impossible brief."
    with pytest.raises(ValueError, match="hard constraint"):
        plan.build(notes)


def test_api_roundtrip():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    r = c.post("/api/plan", json={"notes": RADAR})
    assert r.status_code == 200 and r.json()["study"]["recommended"]
    assert c.post("/api/plan", json={"notes": "short"}).status_code == 422
    assert "PoC Scoping Desk" in c.get("/").text
