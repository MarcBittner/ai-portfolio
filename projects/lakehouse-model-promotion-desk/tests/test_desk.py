import numpy as np
import pytest
from fastapi.testclient import TestClient

from promodesk.app import create_app
from promodesk.desk import psi


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    return TestClient(create_app(tmp_path_factory.mktemp("state")))


@pytest.fixture(autouse=True)
def fresh(client):
    client.post("/api/reset")


def to_week(client, week):
    while client.get("/api/desk").json()["week"] < week:
        client.post("/api/next-week")


def gate(client, recipe):
    client.post(f"/api/train/{recipe}")
    return client.post("/api/gates").json()


def test_psi_is_zero_for_identical_and_large_for_shifted():
    a = np.arange(1000.0)
    assert psi(a, a) < 0.001
    assert psi(a, a + 500) > 0.25


def test_new_hub_shows_as_drift_and_hurts_the_champion(client):
    before = client.get("/api/desk").json()
    to_week(client, 14)
    after = client.get("/api/desk").json()
    assert all(d["status"] == "stable" for d in before["drift"])
    assert {d["column"] for d in after["drift"] if d["status"] == "drifted"} >= {"distance_km", "new_hub"}
    assert after["history"][-1]["caught"] < before["history"][-1]["caught"] - 0.05


def test_recent_recipe_passes_promotes_and_rolls_back(client):
    to_week(client, 14)
    seen = gate(client, "recent")
    assert seen["gates"]["passed"], seen["gates"]["checks"]
    new = client.post("/api/promote").json()
    assert new["champion"]["version"] == seen["gates"]["challenger"]
    assert client.post("/api/rollback").json()["champion"]["version"] == seen["gates"]["champion"]


@pytest.mark.parametrize("recipe,failing", [
    ("leaky", "Every input is known when the van leaves"),
    ("refit", "Catches more late parcels with the same calls"),
])
def test_bad_challengers_are_blocked(client, recipe, failing):
    to_week(client, 14)
    g = gate(client, recipe)["gates"]
    assert failing in [c["name"] for c in g["checks"] if not c["passed"]]
    assert client.post("/api/promote").status_code == 409


def test_promotion_needs_gates_from_the_current_week(client):
    to_week(client, 14)
    gate(client, "recent")
    client.post("/api/next-week")
    assert client.post("/api/promote").status_code == 409


def test_reset_leaves_only_the_first_release(client):
    client.post("/api/train/recent")
    view = client.post("/api/reset").json()
    assert len(view["versions"]) == 1 and view["challenger"] is None and view["week"] == 10
