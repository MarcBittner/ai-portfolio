import pytest
from fastapi.testclient import TestClient

from retrystorm import main
from retrystorm.engine import event_budget
from retrystorm.main import app

web = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def case():
    return web.get("/api/sample").json()


def test_sample_runs_and_comes_back_stuck(case):
    r = web.post("/api/rehearse", json=case)
    assert r.status_code == 200
    body = r.json()
    assert body["outcome"]["recovered"] is False
    assert [x["name"] for x in body["layers"]] == ["client SDK", "edge to inference-api", "inference-api to quota-api"]
    assert len(body["outcome"]["series"]["good"]) == len(body["outcome"]["series"]["start"])


def test_applying_the_recommended_fix_ends_the_storm(case):
    fixes = web.post("/api/fixes", json=case).json()["fixes"]
    best = next(f for f in fixes if f["recommended"])
    again = web.post("/api/rehearse", json={**case, "manifests": best["manifests"]}).json()
    assert again["outcome"]["recovered"] is True


def test_ways_out_carry_a_patch(case):
    ways = web.post("/api/ways-out", json=case).json()["ways"]
    assert {w["key"] for w in ways} == {"wait", "roll", "restart", "scale", "shed"}
    assert "fault:" in next(w for w in ways if w["key"] == "shed")["patch"]


@pytest.mark.parametrize(
    "change, words",
    [
        ({"manifests": ""}, "No Deployment"),
        ({"manifests": "x" * 80_000}, "64 KB"),
        ({"rate": 0}, "Requests per second"),
        ({"rate": "many"}, "Requests per second"),
        ({"service_ms": None}, "One call takes"),
        ({"trigger": {"kind": "slow", "factor": 4, "seconds": 9999}}, "Lasts"),
        ({"trigger": {"kind": "fire", "factor": 4, "seconds": 9}}, "What goes wrong"),
    ],
)
def test_wrong_input_gets_a_sentence(case, change, words):
    r = web.post("/api/rehearse", json={**case, **change})
    assert r.status_code == 422
    assert words in r.json()["error"]


def test_broken_json_and_huge_bodies():
    assert web.post("/api/rehearse", content="{").status_code == 422
    assert web.post("/api/rehearse", content="x" * 300_000).status_code == 413


def test_infinite_numbers_are_refused(case):
    text = web.build_request("POST", "/x", json=case).content.decode().replace('"rate":280', '"rate":1e999')
    assert web.post("/api/rehearse", content=text, headers={"content-type": "application/json"}).status_code == 422


def test_a_case_that_is_too_heavy_stops(case, monkeypatch):
    monkeypatch.setattr(main, "event_budget", lambda: event_budget(100_000))
    r = web.post("/api/fixes", json={**case, "rate": 281})
    assert r.status_code == 422 and "too many calls" in r.json()["error"]


def test_health_and_unknown_address():
    assert web.get("/health").json() == {"status": "ok"}
    assert web.get("/api/nothing").status_code == 404


def test_measured_runs_are_shown_beside_the_replay():
    body = web.get("/api/measured").json()
    assert body["when"] and body["where"]
    for r in body["runs"]:
        assert len(r["measured"]) == len(r["replayed"]) == len(r["start"])
