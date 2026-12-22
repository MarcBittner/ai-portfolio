import pytest
from fastapi.testclient import TestClient

from adcost import data, engine, standards
from adcost.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset():
    client.post("/api/reset")


def test_team_service_and_vendor_totals_reconcile():
    c = client.get("/api/costs").json()
    assert sum(c["by_team"].values()) == sum(c["by_service"].values()) == sum(c["by_vendor"].values()) == c["total"]


def test_tagging_moves_spend_to_an_owner():
    before = client.get("/api/costs").json()
    assert client.post("/api/resources/r13/tags", json={"service": "bid-gateway"}).status_code == 200
    after = client.get("/api/costs").json()
    assert after["by_team"]["Unallocated"] == before["by_team"]["Unallocated"] - 23000
    assert after["by_team"]["Bidding"] == before["by_team"]["Bidding"] + 23000
    assert client.post("/api/resources/r13/tags", json={"service": "bid-gateway"}).status_code == 404
    assert client.post("/api/resources/r12/tags", json={"service": "nope"}).status_code == 422


def walk(fid, steps=3):
    for _ in range(steps):
        f = client.post(f"/api/findings/{fid}/advance").json()
    return f


def test_saving_counts_only_when_the_meter_confirms():
    done = walk("f1")
    assert (done["state"], done["realised"]) == ("verified", 58000 - 36500)
    assert client.post("/api/findings/f1/advance").status_code == 409
    short = walk("f4")
    assert short["state"] == "in progress" and "Not counted" in short["note"]
    assert client.get("/api/findings").json()["summary"]["verified"] == 21500


def test_hand_written_plan_fails_and_module_plan_passes():
    good = client.post("/api/plans/compliant/check").json()
    assert good["failed"] == 0 and len(good["results"]) >= 7
    bad = client.post("/api/plans/hand_written/check").json()
    failed = {r["rule"] for r in bad["results"] if not r["ok"]}
    assert failed == {"Cost tags", "Instance family", "Volume type", "Encryption", "Production capacity", "Zone resilience"}
    assert client.post("/api/plans/../check").status_code == 404


def test_deleted_resources_are_ignored():
    plan = {"resource_changes": [{"type": "aws_launch_template", "change": {"after": None}}]}
    assert standards.check(plan) == []


def test_commitment_math():
    flat = [100.0] * 10
    exact = engine.commitment(flat, 72)
    assert (exact["coverage_pct"], exact["utilisation_pct"], exact["saving"], exact["unused"]) == (100.0, 100.0, 280, 0)
    over = engine.commitment(flat, 144)
    assert over["saving"] == -440 and over["utilisation_pct"] == 50.0
    assert engine.commitment(flat, 0)["saving"] == 0


def test_recommendation_stays_inside_the_coverage_standard():
    s = standards.STANDARDS
    best = engine.best_commitment(data.hourly_usage(), s["coverage_min_pct"], s["coverage_max_pct"])
    assert s["coverage_min_pct"] <= best["coverage_pct"] <= s["coverage_max_pct"] and best["saving"] > 0


def test_summary_follows_the_data():
    walk("f3")
    text = " ".join(client.get("/api/summary").json()["facts"])
    assert "$23,000 a month against" in text
    assert client.get("/").status_code == 200 and client.get("/health").json() == {"ok": True}
