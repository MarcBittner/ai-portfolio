import numpy as np
import pytest
from fastapi.testclient import TestClient

from edgedistill.api import app
from edgedistill.corpus import EVENTS, RARE_IDS, make
from edgedistill.loop import PER_ROUND


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_corpus_is_reproducible_and_rare_events_are_rare():
    a, b = make(4000, seed=3), make(4000, seed=3)
    assert np.array_equal(a.x, b.x)
    assert 0.02 < np.isin(a.y, RARE_IDS).mean() < 0.12


def test_targeted_picking_finds_more_rare_clips_and_improves_recall(client):
    client.post("/reset")
    start = client.get("/state").json()["history"][0]
    for _ in range(2):
        targeted = client.post("/round", json={"strategy": "targeted"}).json()
    client.post("/reset")
    for _ in range(2):
        random = client.post("/round", json={"strategy": "random"}).json()
    t, r = targeted["history"], random["history"]
    assert t[-1]["student"] > start["student"] + 0.15
    assert sum(h["rare_added"] for h in t) > 3 * sum(h["rare_added"] for h in r)
    assert t[-1]["labelled"] == start["labelled"] + 2 * PER_ROUND
    assert len(targeted["added"]) == 8


def test_student_is_far_smaller_than_teacher(client):
    cost = client.get("/state").json()["cost"]
    assert cost["teacher_params"] > 50 * cost["student_params"]
    assert cost["adapter_params"] < 0.03 * cost["teacher_params"]


def test_search_retrieves_then_reranks(client):
    body = client.post("/search", json={"event": RARE_IDS[0], "condition": "night"}).json()
    assert body["reranked"] <= 200 and len(body["results"]) == 12
    assert {r["condition"] for r in body["results"]} == {"night"}
    scores = [r["score"] for r in body["results"]]
    assert scores == sorted(scores, reverse=True)


def test_bad_input_and_round_limit(client):
    assert client.post("/search", json={"event": 0}).status_code == 422
    assert client.post("/round", json={"strategy": "x"}).status_code == 422
    client.post("/reset")
    codes = [client.post("/round", json={"strategy": "random"}).status_code for _ in range(5)]
    assert codes == [200] * 4 + [409]
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/").status_code == 200
    assert len(EVENTS) == 12
