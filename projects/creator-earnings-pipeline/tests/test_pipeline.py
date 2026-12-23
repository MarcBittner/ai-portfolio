import pytest
from fastapi.testclient import TestClient

from earnings import data, pipeline
from earnings.api import app


def check(result, key):
    return next(c for c in result["checks"] if c["key"] == key)


def test_first_day_is_clean():
    r = pipeline.run(1)
    assert r["publish"]
    assert [c["status"] for c in r["checks"]] == ["pass"] * 4


def test_redelivered_rows_are_not_paid_twice():
    r = pipeline.run(2)
    assert check(r, "unique")["detail"].startswith("30 rows")
    assert check(r, "unique")["status"] == "pass"


def test_amounts_sent_in_cents_block_publishing_until_held_or_corrected():
    broken = pipeline.run(3)
    assert not broken["publish"] and check(broken, "price")["status"] == "fail"
    held = pipeline.run(3, hold=True)
    assert held["publish"] and held["held"] > 0
    fixed = pipeline.run(3, corrected=True)
    assert fixed["publish"] and check(fixed, "price")["status"] == "pass"
    assert fixed["total_commission"] > held["total_commission"]


def test_late_orders_restate_their_own_day():
    r = pipeline.run(4, corrected=True)
    assert [x["day"] for x in r["restated"]] == [data.day_of(2)]
    assert check(r, "reconcile")["status"] == "pass"


@pytest.mark.parametrize("day", range(1, data.DAYS + 1))
@pytest.mark.parametrize("hold", [False, True])
def test_incremental_equals_full_rebuild(day, hold):
    r = pipeline.run(day, hold=hold)
    assert check(r, "rebuild")["status"] == "pass"
    assert r["work"]["rows_incremental"] <= r["work"]["rows_full"]


def test_returns_remove_commission():
    r = pipeline.run(5, corrected=True)
    assert r["delivered"]["returns"] > 0 and r["restated"]
    assert all(x["now"] < x["was"] for x in r["restated"])


def test_api():
    client = TestClient(app)
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/api/run?day=2").json()["day"] == 2
    assert client.get("/api/run?day=9").status_code == 422
    assert "row_number" in client.get("/api/sql").json()["Credit each order to a creator"]
    assert "creator earnings" in client.get("/").text
