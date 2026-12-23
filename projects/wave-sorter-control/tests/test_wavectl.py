import pytest
from fastapi.testclient import TestClient

from wavectl import commissioning
from wavectl.api import app
from wavectl.model import trained
from wavectl.routing import BadTelegram

client = TestClient(app)


def floor(session, path="", body=None):
    headers = {"x-session": session}
    if body is None and not path:
        return client.get("/api/floor", headers=headers).json()
    return client.post(f"/api/floor/{path}", json=body, headers=headers).json()


def shift(session, *steps):
    floor(session, "reset", {})
    for path, body in steps:
        floor(session, path, body)
    return floor(session, "tick", {"minutes": 600})


def late(snapshot):
    return [w["id"] for w in snapshot["waves"] if w["status"] == "Shipped late"]


def test_every_carton_is_packed_once():
    end = shift("a")
    assert end["done"]
    assert sum(lane["packed"] for lane in end["lanes"]) == sum(w["total"] for w in end["waves"])
    assert all(w["left"] == 0 for w in end["waves"])


def test_release_order_and_flex_lane_save_waves():
    habit = late(shift("b"))
    better = late(shift("c", ("settings", {"policy": "cutoff", "flex": "Air"})))
    assert "W101" in habit
    assert len(better) < len(habit)


def test_jam_pushes_predicted_finish_and_flex_recovers_it():
    before = floor("d", "reset", {})
    floor("d", "settings", {"policy": "cutoff"})
    jammed = floor("d", "jam", {"lane": "D2", "minutes": 25})
    helped = floor("d", "settings", {"flex": "Air"})
    finish = lambda s: s["waves"][1]["margin_min"]
    assert finish(jammed) < finish(helped)
    assert before["clock"] == jammed["clock"] == "06:00"


def test_advice_is_offered_at_shift_start():
    start = floor("e", "reset", {})
    assert any(w["status"] == "Will miss" for w in start["waves"])
    assert start["advice"][0]["saves_min"] > 0


def test_model_beats_rate_math_on_unseen_shifts():
    score = trained()[1]
    assert score["model_error_min"] < score["rate_math_error_min"]


def test_checkout_finds_swapped_diverts_then_passes():
    loaded = client.post("/api/commissioning/checkout", json=commissioning.AS_LOADED).json()
    assert loaded["passed"] < loaded["total"]
    fixed = client.post("/api/commissioning/checkout", json=commissioning.DRAWING).json()
    assert fixed["passed"] == fixed["total"] == 7


def test_bad_telegram_is_rejected_with_the_format():
    body = {"telegram": "SCAN|SC01|x", "mapping": commissioning.DRAWING}
    reply = client.post("/api/commissioning/telegram", json=body)
    assert reply.status_code == 422 and "SCAN|" in reply.json()["detail"]
    with pytest.raises(BadTelegram):
        commissioning.make_router(commissioning.DRAWING).route("hello")


def test_resend_is_ignored():
    router = commissioning.make_router(commissioning.DRAWING)
    assert router.route("SCAN|SC01|1|PKG-AIR-001")["command"] == "DIVERT|D2|PKG-AIR-001"
    assert router.route("SCAN|SC01|1|PKG-AIR-001")["command"] is None
