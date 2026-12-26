import copy
import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from notepin.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def alone(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture(scope="module")
def start():
    return client.get("/api/start").json()


def solve(note, **more):
    reading = client.post("/api/read", json={"text": note["text"]}).json()
    r = client.post("/api/decide", json={"reading": reading, "fix": note["fix"], **more})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_inbox_shows_each_state_and_can_be_finished(start):
    n = {x["id"]: x for x in start["notes"]}
    assert [solve(n[i])["state"] for i in range(1, 7)] == ["conflict", "placed", "ask", "conflict", "ask", "placed"]
    first = solve(n[1])
    assert first["nearest"]["id"] == "C-23"
    assert solve(n[1], dropped=first["relax"][0]["clauses"])["asset"] == "C-13"
    assert solve(n[4], dropped=[1])["asset"] == "C-12"
    assert solve(n[5], answers=[{"key": "road", "value": "Quarry Road"}])["asset"] == "C-62"


def test_a_decision_is_the_same_twice_and_for_many_at_once(start):
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda _: solve(start["notes"][0], areas=True), range(16)))
    assert all(g == got[0] for g in got)


def test_wrong_input_is_named(start):
    assert client.post("/api/read", json={"text": ""}).status_code == 422
    assert client.post("/api/read", json={"text": "  \x00 "}).json()["error"] == "The note is empty."
    assert client.post("/api/read", json={"text": "x" * 601}).status_code == 422
    assert client.post("/api/read", content=b"{", headers={"content-type": "application/json"}).status_code == 422
    r = client.post("/api/decide", json={"reading": {"clauses": [{"kind": "road", "line": "Elm Street", "quote": "Elm Street"}]}})
    assert r.status_code == 422 and "does not belong to this map" in r.json()["error"]
    r = client.post("/api/decide", json={"reading": {"clauses": []}, "fix": {"lon": 1, "lat": 99, "accuracy": 5}})
    assert r.status_code == 422
    assert client.post("/api/read", content=b"x" * 1_600_000).status_code == 413
    assert client.post("/api/trial", json={"use_model": True}).status_code == 409
    assert client.post("/api/trial", json={"added": [{"id": "x", "text": "a", "meant": "Z-9"}]}).status_code == 422


def change(geo, i, **at):
    out = copy.deepcopy(geo)
    out["features"][i].update(at)
    return out


def test_an_own_map_is_checked_before_it_is_used(start):
    geo = start["network"]
    last = len(geo["features"]) - 1

    def said(g):
        r = client.post("/api/map", json={"network": g})
        return r.status_code, r.json().get("error", "")

    assert client.post("/api/map", json={"network": geo}).json()["assets"] == 40
    point = {"type": "Point", "coordinates": [489000.0, 4878000.0]}
    assert "EPSG:4326" in said(change(geo, last, geometry=point))[1]
    assert "latitude first" in said(change(geo, last, geometry={"type": "Point", "coordinates": [44.0, -99.6]}))[1]
    assert "covers more than 40 km" in said(change(geo, last, geometry={"type": "Point", "coordinates": [-98.0, 44.0]}))[1]
    assert "Only Point and LineString" in said(change(geo, last, geometry={"type": "Polygon", "coordinates": []}))[1]
    assert "Two assets have the id" in said(change(geo, last, properties={"id": "c-11", "kind": "culvert"}))[1]
    assert 'property "id"' in said(change(geo, last, properties=None))[1]
    for bad in ({}, {"features": []}, {"features": [1]}, {"features": "x"}):
        assert said(bad)[0] == 422


def test_an_own_map_answers_with_its_own_names():
    def at(x, y):
        return [round(8 + x / 78000, 7), round(45 + y / 111000, 7)]
    geo = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"kind": "road", "name": "Elm Street"},
         "geometry": {"type": "LineString", "coordinates": [at(0, 0), at(2000, 0)]}},
        *[{"type": "Feature", "properties": {"id": i, "kind": k}, "geometry": {"type": "Point", "coordinates": at(x, 0)}}
          for i, k, x in (("H-1", "hydrant", 100), ("H-2", "hydrant", 500), ("V-1", "valve", 900))]]}
    text = "hydrant leaking on Elm St, 400 m west of V-1"
    reading = client.post("/api/read", json={"text": text, "network": geo}).json()
    got = client.post("/api/decide", json={"reading": reading, "network": geo}).json()
    assert (got["state"], got["asset"]) == ("placed", "H-2")


def test_a_visitor_note_joins_the_test(start):
    added = [{"id": "you-1", "text": start["notes"][0]["text"], "fix": start["notes"][0]["fix"], "meant": "C-23"}]
    out = client.post("/api/trial", json={"added": added}).json()
    words = next(r for r in out["rows"] if r["key"] == "words")
    assert out["total"] == 41 and words["wrong"] == 3 and json.dumps(words["results"][-1]) == \
        '{"id": "you-1", "result": "wrong", "asset": "C-13"}'


def test_health():
    assert client.get("/health").json() == {"ok": True, "assets": 40, "model": False}
