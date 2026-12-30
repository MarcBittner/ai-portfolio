from fastapi.testclient import TestClient

from recocut import engine
from recocut.api import app

client = TestClient(app)


def review(**q):
    return client.get("/api/review", params=q).json()


def test_a_healthy_group_takes_the_next_step_of_traffic():
    d = review(new=5)
    assert d["rollout"]["new"] == {"now": 5, "next": 25, "rolled_back": False}
    assert all(g["pass"] for g in d["groups"])


def test_a_fault_in_serving_sends_every_group_back_to_the_old_recommender():
    for fault in engine.FAULTS:
        if fault == "none":
            continue
        d = review(fault=fault, active=25, lapsed=25, new=25)
        assert d["rollout"]["active"] == {"now": 0, "next": None, "rolled_back": True}, fault
        assert not any(g["pass"] for g in d["groups"] if fault != "index_partial" or g["segment"] == "active"), fault


def test_the_old_recommender_has_nothing_for_a_new_reader_and_the_new_one_has_ten():
    rid = engine.examples()["new"][0]
    d = client.get(f"/api/reader/{rid}").json()
    assert d["old"] == [] and len(d["new"]) == engine.K
    assert not set(d["today"]) & {b["title"] for b in d["new"]}


def test_a_small_gap_on_few_readers_is_not_a_ship():
    assert client.get("/api/ab", params={"users": 500, "lift": 0.05}).json()["verdict"].startswith("Keep running")
    assert client.get("/api/ab", params={"users": 200000, "lift": 0.05}).json()["verdict"].startswith("Ship")
    assert client.get("/api/ab", params={"users": 200000, "lift": -0.05}).json()["verdict"].startswith("Roll back")


def test_bad_input_is_refused():
    for url in ["/api/ab?users=1", "/api/review?fault=x", "/api/review?new=7", "/api/reader/99999", "/api/reader/1?fault=x"]:
        assert client.get(url).status_code == 422, url
