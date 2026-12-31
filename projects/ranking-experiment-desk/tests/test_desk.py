from fastapi.testclient import TestClient

from rankdesk.api import app
from rankdesk.world import PLAYERS

c = TestClient(app)
BLEND = {"popular": 0.4, "played_together": 0.6, "taste": 1, "trending": 0}


def test_blend_beats_the_popular_list_on_the_held_out_week():
    d = c.post("/api/evaluate", json=BLEND).json()
    assert d["verdict"] == "better" and d["difference"]["low"] > 0
    same = c.post("/api/evaluate", json={"popular": 1}).json()
    assert same["verdict"] == "unclear" and same["difference"]["mean"] == 0


def test_sound_test_ships_and_lossy_logging_is_refused():
    ok = c.post("/api/simulate", json={**BLEND, "users": 8000}).json()["result"]
    assert ok["verdict"] == "ship" and ok["low"] > 0
    bad = c.post("/api/simulate", json={**BLEND, "users": 8000, "logging_fault": True}).json()["result"]
    assert bad["verdict"] == "invalid" and bad["split_p"] < 0.001


def test_own_counts():
    few = c.post("/api/readout", json={"users_a": 100, "hits_a": 10, "users_b": 100, "hits_b": 20}).json()["result"]
    assert few["verdict"] == "wait" and few["needed_per_arm"] > 100
    flat = c.post("/api/readout", json={"users_a": 50000, "hits_a": 5000, "users_b": 50000, "hits_b": 5010}).json()["result"]
    assert flat["verdict"] == "no-difference"
    worse = c.post("/api/readout", json={"users_a": 50000, "hits_a": 5000, "users_b": 50000, "hits_b": 4000}).json()["result"]
    assert worse["verdict"] == "stop"


def test_every_group_is_measured_and_offered():
    groups = c.post("/api/evaluate", json=BLEND).json()["groups"]
    assert all(g["players"] >= 20 for g in groups)
    listed = c.get("/api/setup").json()["players"]
    assert any(p["play_limit"] for p in listed) and any(p["segment"] == "new" for p in listed)


def test_wrong_input_names_the_field():
    r = c.post("/api/readout", json={"users_a": 10, "hits_a": 11, "users_b": 10, "hits_b": 1})
    assert r.status_code == 422 and r.json()["error"].startswith("hits_a")
    r = c.post("/api/evaluate", json={"taste": 7})
    assert r.status_code == 422 and r.json()["error"].startswith("taste:")


def test_player_with_a_play_limit_gets_no_list():
    limited = next(p["id"] for p in PLAYERS if p["play_limit"])
    other = next(p["id"] for p in PLAYERS if not p["play_limit"] and p["plays"])
    assert c.post("/api/player", json={**BLEND, "player": limited}).json()["list"] == []
    d = c.post("/api/player", json={**BLEND, "player": other}).json()
    assert len(d["list"]) == 5 and not {i["game"] for i in d["list"]} & {h["game"] for h in d["history"]}
    assert c.post("/api/player", json={"player": "nobody"}).status_code == 404
