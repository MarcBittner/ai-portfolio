import pytest
from fastapi.testclient import TestClient

from surge.main import SAMPLE, app

client = TestClient(app)


def post(path, status=200, **kw):
    r = client.post(path, json={"files": SAMPLE} | kw)
    assert r.status_code == status, r.text[:300]
    return r.json()


def test_first_screen_names_the_failure():
    d = post("/api/check")
    v = d["current"]["verdict"]
    assert v["title"] == "Not ready for Fri 5 Nov"
    assert "gate-scan turns people away for 20 minutes, first at 6:50 pm. Its error budget has 14 left." in v["points"]
    assert d["days"][0] == "Mon 1 Nov, 9:00 am" and d["freeze"] == "Fri 5 Nov, 1:00 pm"


def test_plan_then_apply_then_check():
    p = post("/api/plan", day=3)
    assert p["scenario"]["verdict"]["level"] == "spends"
    assert any(c["id"] == "pause:highlight-render" for c in p["changes"])
    assert [c["title"] for c in p["closed"]] == ["A vCPU quota increase"]
    after = client.post("/api/check", json={"files": p["files"]}).json()
    assert after["current"]["verdict"] == p["scenario"]["verdict"]


def test_two_visitors_do_not_share_anything():
    mine = SAMPLE | {"kickoffs.csv": SAMPLE["kickoffs.csv"].replace("1450", "10").replace("1380", "10")}
    a = client.post("/api/check", json={"files": mine}).json()
    assert a["waves"][0]["games"] == 10
    assert post("/api/check")["waves"][0]["games"] == 1450
    assert client.get("/api/sample").json()["files"] == SAMPLE


@pytest.mark.parametrize("body,status", [
    ({"files": {}}, 422), ({"files": SAMPLE, "turnout": 900}, 422), ({"files": SAMPLE, "turnout": "x"}, 422),
    ({"files": SAMPLE | {"platform.tf": "a" * 70_000}}, 422), ({"files": SAMPLE | {"platform.tf": "a" * 700_000}}, 413)])
def test_bad_requests(body, status):
    assert client.post("/api/check", json=body).status_code == status


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
