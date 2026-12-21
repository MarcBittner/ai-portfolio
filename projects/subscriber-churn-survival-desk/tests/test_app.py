import numpy as np
import pytest
from fastapi.testclient import TestClient

from churndesk import data, models
from churndesk.api import app
from churndesk.service import desk


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        desk()
        yield c


def test_health(client):
    assert client.get("/health").text == "ok"


def test_generation_is_deterministic():
    a = data.generate(3, 300)
    b = data.generate(3, 300)
    assert np.array_equal(a["panel"], b["panel"])


def test_lifecycle_matrix_rows_sum_to_one(client):
    m = client.get("/api/overview").json()["matrix"]
    assert all(abs(sum(r) - 1) < 0.01 for r in m)
    assert m[3] == [0, 0, 0, 1]


def test_survival_curve_is_non_increasing(client):
    r = client.get("/api/at-risk?limit=5").json()
    assert len(r) == 5
    for c in r:
        assert all(a >= b for a, b in zip(c["survival"], c["survival"][1:], strict=False))
        assert abs(sum(c["state_in_4w"].values()) - 100) < 0.5


def test_risk_sorted_and_actions_follow_uplift(client):
    r = client.get("/api/at-risk?limit=10").json()
    assert [c["risk_4w"] for c in r] == sorted((c["risk_4w"] for c in r), reverse=True)
    for c in r:
        if c["segment"] == "sleeping dog":
            assert c["action"].startswith("No incentive")


def test_uplift_targeting_beats_offering_everyone(client):
    u = client.get("/api/uplift").json()
    by = {p["targeting"]: p for p in u["policies"]}
    assert by["highest modelled uplift"]["net_dollars_per_offer"] > by["offer everyone"]["net_dollars_per_offer"]
    effects = {b["reason"]: b["measured_effect_pp"] for b in u["by_reason"]}
    assert effects["price"] > 0 > effects["delivery"]


def test_psi_zero_for_identical_and_large_for_shift():
    x = np.random.default_rng(0).poisson(1.0, 2000).astype(float)
    assert models.psi(x, x) < 0.01
    assert models.psi(x, x + 3) > 0.25


def test_drift_alerts_then_retrain_gate(client):
    assert client.post("/api/drift", json={"scenario": "bogus"}).status_code == 422
    m = client.post("/api/drift", json={"scenario": "carrier_change"}).json()
    assert m["alert"] and "late_4w" in m["alarms"]
    r = client.post("/api/retrain").json()
    assert r["promoted"] is True
    assert r["monitoring"]["model"] == "v2"
    assert r["monitoring"]["registry"][-1]["event"] == "promoted"



def test_reset_restores_launch_model(client):
    m = client.post("/api/reset").json()
    assert m["model"] == "v1" and len(m["registry"]) == 1 and not m["alert"]
    assert client.post("/api/drift", json={"scenario": "carrier_change"}).json()["alert"]
    client.post("/api/reset")
