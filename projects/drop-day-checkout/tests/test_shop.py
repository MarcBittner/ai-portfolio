import os

import pytest
from fastapi.testclient import TestClient

from dropday.app import create_app
from dropday.memory import MemoryBackend
from dropday.shop import SIZES, Drop, Settings, rows_needed, traffic


def backends():
    yield "memory"
    if os.environ.get("SPANNER_EMULATOR_HOST") and os.environ.get("PUBSUB_EMULATOR_HOST"):
        yield "gcp"


@pytest.fixture(params=list(backends()), scope="module")
def backend(request):
    if request.param == "memory":
        return MemoryBackend()
    from dropday.gcp import GcpBackend

    return GcpBackend(database="test")


def test_repeats_take_no_stock(backend):
    s = Drop(backend).run(Settings())
    assert s["counts"]["repeat"] == 30
    assert s["units_held_twice"] == 0
    assert s["books_balance"]
    assert all(x["left"] >= 0 for x in s["sizes"])


def test_without_the_check_stock_is_held_twice(backend):
    s = Drop(backend).run(Settings(idempotent=False))
    assert s["units_held_twice"] > 0
    assert s["books_balance"]


def test_failing_service_dead_letters_then_replays(backend):
    drop = Drop(backend)
    s = drop.run(Settings(failing_size="M"))
    m = next(x for x in s["sizes"] if x["size"] == "M")
    assert m["held"] == 0 and s["dead_letters"] > 0
    assert s["counts"]["failed"] == 3 * s["dead_letters"]
    s = drop.replay()
    m = next(x for x in s["sizes"] if x["size"] == "M")
    assert m["held"] > 0 and s["dead_letters"] == 0 and s["units_held_twice"] == 0 and s["books_balance"]


def test_traffic_repeats_arrive_after_the_first_send():
    messages = traffic(Settings(shoppers=50, repeat_percent=50))
    assert len(messages) == 75 and len({m.order_id for m in messages}) == 50


def test_rows_needed():
    assert rows_needed(2000, 10) == {"per_row_limit": 100, "counter_rows": 29}
    assert rows_needed(1, 10)["counter_rows"] == 1


def test_api():
    client = TestClient(create_app(MemoryBackend()))
    assert client.get("/health").json()["backend_ready"]
    assert client.get("/api/state").json()["sizes"][0]["left"] == SIZES["XS"]
    assert client.post("/api/run", json={}).json()["books_balance"]
    assert client.post("/api/run", json={"failing_size": "ZZ"}).status_code == 422
    assert client.post("/api/run", json={"shoppers": 9000}).status_code == 422
    assert client.get("/api/rows?commit_ms=0").status_code == 422
    assert "Drop day checkout" in client.get("/").text
