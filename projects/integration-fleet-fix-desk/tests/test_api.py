import pytest
from fastapi.testclient import TestClient
from test_desk import CODE, DATES, FIX_COLUMN, FIX_DATES

from fleetfix import desk
from fleetfix.main import app


@pytest.fixture(scope="module")
def web():
    with TestClient(app) as c:
        yield c


def test_the_guided_path(web):
    night = web.post("/api/night", json={"log": []}).json()
    top = night["causes"][0]
    cause = web.post("/api/cause", json={"cause": top["id"]}).json()
    best = next(o for o in cause["options"] if o["best"])
    item = {"type": "release", "cause": top["id"], "layer": best["layer"], "target": best["target"], "patch": cause["patch"]}
    first = web.post("/api/prove", json={"step": item}).json()
    assert not first["may_release"] and first["to_settle"] == best["pins"] + best["clears"]
    assert web.post("/api/step", json={"step": item}).status_code == 422
    item["settle"] = True
    assert web.post("/api/prove", json={"step": item}).json()["may_release"]
    after = web.post("/api/step", json={"step": item}).json()
    assert after["stopped"] == night["stopped"] - top["stopped"]
    assert web.post("/api/replay", json={"log": [item], "index": 0}).json()["written"] == 0


def test_two_visitors_do_not_see_each_other(web):
    one = web.post("/api/night", json={"log": [FIX_DATES]}).json()
    two = web.post("/api/night", json={"log": []}).json()
    assert one["stopped"] < two["stopped"] and not two["releases"]


def test_steps_survive_a_restart(web):
    before = web.post("/api/night", json={"log": [FIX_DATES, FIX_COLUMN]}).json()
    for cached in (desk._after, desk.tonight, desk.the_world):
        cached.cache_clear()
    assert web.post("/api/night", json={"log": [FIX_DATES, FIX_COLUMN]}).json() == before


def test_a_log_that_no_longer_fits_asks_for_a_reset(web):
    stale = {**FIX_DATES, "settle": False}
    r = web.post("/api/night", json={"log": [stale]})
    assert r.status_code == 409 and r.json()["reset"]
    assert web.post("/api/night", json={"log": ["x"]}).json()["reset"]


@pytest.mark.parametrize(("path", "body", "code"), [
    ("cause", {"cause": "nothing"}, 422),
    ("cause", {"cause": DATES, "patch": "date_format: ["}, 422),
    ("cause", {"cause": DATES, "patch": "format: fixed"}, 422),
    ("prove", {"step": {**FIX_DATES, "target": "nowhere"}}, 422),
    ("prove", {"step": {"type": "ask", "cause": DATES}}, 422),
    ("prove", {"step": {**FIX_DATES, "layer": "roof"}}, 422),
    ("replay", {"index": 3}, 422),
    ("try", {"source": "nowhere", "text": ""}, 422),
    ("try", {"source": "lumen-vision", "text": "x" * 60_001}, 422),
    ("try", {"source": "lumen-vision", "text": "x" * 300_000}, 413),
])
def test_wrong_input_gets_a_sentence(web, path, body, code):
    r = web.post(f"/api/{path}", json=body)
    assert r.status_code == code and isinstance(r.json()["detail"], str)


def test_a_visitors_own_file(web):
    sources = {s["id"]: s for s in web.get("/api/sources").json()}
    assert len(sources) == 16
    text = sources["lumen-vision"]["sample"]
    assert web.post("/api/try", json={"source": "lumen-vision", "text": text}).json()["status"] == "ok"
    r = web.post("/api/try", json={"source": "lumen-vision", "text": text, "patch": "date_format: YYYYMMDD"}).json()
    assert r["status"] == "failed" and r["problem"]["count"] > 1
    odd = web.post("/api/try", json={"source": "lumen-vision", "text": '"\x00;;;\n"a;"b\n;;;;;;;;'}).json()
    assert odd["status"] == "failed"


def test_code_cause_offers_meanings(web):
    c = web.post("/api/cause", json={"cause": CODE}).json()
    assert len(c["suggestion"]["choices"]) == 5 and not c["options"]
    c = web.post("/api/cause", json={"cause": CODE, "patch": "tiers: {DP: employee_partner}"}).json()
    assert next(o for o in c["options"] if o["best"])["left"] == 0


def test_health_and_page(web):
    assert web.get("/health").json() == {"status": "ok", "integrations": 2400}
    assert "Integration fleet fix desk" in web.get("/").text
