import pytest
from fastapi.testclient import TestClient

from onerevenue.app import app, warehouse
from onerevenue.data import MONTHS
from onerevenue.warehouse import FAULTS

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    warehouse.reset()


@pytest.mark.parametrize("month", MONTHS)
def test_every_difference_is_explained(month):
    cards = client.get("/api/state", params={"month": month}).json()["reports"]
    assert [c["unexplained_usd"] for c in cards] == [0, 0, 0]
    assert all(c["legacy_usd"] != c["model_usd"] for c in cards)


@pytest.mark.parametrize("fault", FAULTS)
def test_bad_load_is_held_then_fixed(fault):
    good = client.get("/api/state").json()
    broken = client.post(f"/api/break/{fault}").json()
    assert broken["tests_failed"] >= 1 and broken["version"] == good["version"]
    assert [c["model_usd"] for c in broken["reports"]] == [c["model_usd"] for c in good["reports"]]
    assert broken["blocked"]["would_publish_usd"] != broken["blocked"]["published_usd"]
    assert client.post("/api/retire/board_deck").status_code == 409
    assert client.post("/api/investigate").json()["investigation"]["cause"]
    fixed = client.post("/api/fix").json()
    assert fixed["blocked"] is None and fixed["version"] == good["version"] + 1
    assert [c["model_usd"] for c in fixed["reports"]] == [c["model_usd"] for c in good["reports"]]


def test_retire_report():
    cards = client.post("/api/retire/retail_report").json()["reports"]
    assert [c["retired"] for c in cards] == [False, True, False]


def test_incremental_is_cheaper():
    out = client.post("/api/cost", json={}).json()
    assert all(t["incremental_usd"] < t["full_usd"] for t in out["tables"])
    assert client.post("/api/cost", json={"history_days": 0}).status_code == 422
