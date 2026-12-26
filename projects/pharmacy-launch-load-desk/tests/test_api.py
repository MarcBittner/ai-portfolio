import copy

import pytest
from fastapi.testclient import TestClient

from launchload import main

client = TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    main.notes.clear()


def sample():
    return client.get("/api/sample").json()


def ids(s):
    return [i["id"] for i in s["items"]]


def by_id(view):
    return {x["id"]: x for x in view["launches"]}


def test_the_guided_path_failure_and_recovery():
    s = sample()
    today = client.post("/api/plan", json={"scenario": s, "order": ids(s), "hold": False}).json()["today"]
    assert today["late"] == 21473 and today["first_over"]["step"] == "Insurance claim"

    found = client.post("/api/search", json={"scenario": s}).json()
    rows = by_id(found["plan"])
    assert found["plan"]["late"] == 0 and [rows[k]["live"] for k in ("skin", "weight", "health", "employer")] == [
        "8 Feb", "1 Mar", "3 May", "17 May"]
    assert today["net"] - found["plan"]["net"] == 464140
    lean = found["plan"]["leans_on"][0]
    assert lean["name"] == "Rebuild the insurance claim connection"

    next(i for i in s["items"] if i["id"] == lean["id"])["tested_pct"] = lean["half_pct"]
    broken = client.post("/api/plan", json={"scenario": s, "order": found["plan"]["order"], "hold": True}).json()["plan"]
    assert by_id(broken)["health"]["verdict"] == "Not this half"

    again = client.post("/api/search", json={"scenario": s}).json()["plan"]
    assert again["net"] > broken["net"] and by_id(again)["employer"]["live"] == "12 Apr"
    offer = by_id(again)["health"]["offer_pct"]
    next(i for i in s["items"] if i["id"] == "health")["small_start"] = True
    small = client.post("/api/plan", json={"scenario": s, "order": again["order"], "hold": True}).json()["plan"]
    assert offer == 40 and by_id(small)["health"]["first"] == "24 May"
    assert small["net"] > again["net"] and small["late"] == 0


def test_two_visitors_do_not_share_anything():
    a, b = sample(), sample()
    a["weekly_volume"] = 90000
    first = client.post("/api/plan", json={"scenario": b, "order": ids(b), "hold": False}).json()
    client.post("/api/plan", json={"scenario": a, "order": ids(a), "hold": False})
    assert client.post("/api/plan", json={"scenario": b, "order": ids(b), "hold": False}).json() == first
    assert sample() == b


@pytest.mark.parametrize("change, says", [
    (lambda s: s["teams"][0].update(engineers=-3), "Team 1 (Orders and intake), engineers"),
    (lambda s: s.update(weekly_volume=-5), "Prescriptions a week today: should be"),
    (lambda s: s["items"][6].update(tested_pct=900), "Test result, % of expected: should be"),
    (lambda s: s["items"][0].update(due=None), "needs a date"),
    (lambda s: s.update(start="2027-01-05"), "Monday"),
    (lambda s: s["items"][0].update(after=["weight"]) or s["items"][1].update(after=["skin"]), "waits for itself"),
    (lambda s: s.update(steps=[]), "steps"),
    (lambda s: s["items"][0].update(name=""), "name"),
    (lambda s: s["items"][1].update(name="Skin care clinic brand"), "twice"),
    (lambda s: s["items"][0]["effort"].update(ghosts=3), "team that is not in the list"),
])
def test_wrong_input_gets_a_sentence(change, says):
    s = copy.deepcopy(sample())
    change(s)
    r = client.post("/api/search", json={"scenario": s})
    assert r.status_code == 422 and says in r.json()["error"]


def test_order_must_name_each_item_once():
    s = sample()
    for order in ([], ids(s)[1:], ids(s) + ["skin"]):
        r = client.post("/api/plan", json={"scenario": s, "order": order, "hold": True})
        assert r.status_code == 422 and "order" in r.json()["error"]


def test_too_large_and_not_json():
    r = client.post("/api/plan", content=b"x" * 300_000, headers={"content-type": "application/json"})
    assert r.status_code == 413 and "error" in r.json()
    r = client.post("/api/plan", content=b"{", headers={"content-type": "application/json"})
    assert r.status_code == 422 and "error" in r.json()


def test_note_without_a_model_and_with_a_dead_one(monkeypatch):
    s = sample()
    body = {"scenario": s, "order": ids(s), "hold": True}
    assert client.post("/api/note", json=body).json()["source"] == "rules"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    out = client.post("/api/note", json=body)
    assert out.status_code == 200 and out.json()["source"] == "rules" and "did not answer" in out.json()["reason"]


def test_health():
    assert client.get("/health").status_code == 200
    assert client.get("/api/nothing").status_code == 404
