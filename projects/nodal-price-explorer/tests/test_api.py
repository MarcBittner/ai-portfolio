import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from nodal import db, schemas
from nodal.api import app

client = TestClient(app)


@pytest.fixture(autouse=True, scope="module")
def fresh():
    db.reset()


def node(market, code):
    return next(n for n in market["nodes"] if n["code"] == code)


def test_snapshot_shows_the_coast_load_pocket():
    market = client.get("/api/market").json()
    assert len(market["nodes"]) == 48 and not any(n["stale"] for n in market["nodes"])
    hub = node(market, "CST_HUB")
    assert hub["gap"] > 50 and hub["congestion"] > 50
    assert hub["gap"] == pytest.approx(hub["lmp"] - hub["day_ahead"], abs=0.01)


def test_long_ranges_are_averaged_by_hour():
    day = client.get("/api/nodes/CST_HUB/series?hours=24").json()
    week = client.get("/api/nodes/CST_HUB/series?hours=168").json()
    assert day["bucket_minutes"] == 15 and len(day["points"]) == 96
    assert week["bucket_minutes"] == 60 and len(week["points"]) <= 169
    assert week["timing"]["rows_read"] == 672
    assert client.get("/api/nodes/NOPE/series").status_code == 404
    assert client.get("/api/nodes/CST_HUB/series?hours=5").status_code == 422


def test_breaks_are_ranked_and_name_their_driver():
    rows = client.get("/api/breaks").json()
    assert [abs(r["gap"]) for r in rows] == sorted((abs(r["gap"]) for r in rows), reverse=True)
    assert rows[0]["zone"] == "Coast" and rows[0]["driver"] == "congestion"


def test_a_bad_reading_is_rejected_and_the_node_keeps_its_last_price():
    before = client.get("/api/market").json()
    published = client.post("/api/intervals/next").json()
    assert published["accepted"] == 47 and len(published["rejected"]) == 1
    bad = published["rejected"][0]
    assert "does not equal energy + congestion + loss" in bad["reason"]
    after = client.get("/api/market").json()
    held = node(after, bad["node_code"])
    assert held["stale"] and held["lmp"] == node(before, bad["node_code"])["lmp"]
    assert after["at"] > before["at"] and after["rejected"] == 1
    assert client.get("/api/rejected").json()[0] == bad


def test_every_kind_of_fault_is_caught():
    reasons = [client.post("/api/intervals/next").json()["rejected"][0]["reason"] for _ in range(3)]
    assert any(r.startswith("lmp:") for r in reasons) and any(r.startswith("congestion:") for r in reasons)


def test_a_price_that_does_not_add_up_cannot_be_returned():
    with pytest.raises(ValidationError):
        schemas.PriceParts(lmp=50, energy=10, congestion=1, loss=0)
