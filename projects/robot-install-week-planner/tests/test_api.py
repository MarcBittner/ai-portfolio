import copy
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from installweek.main import app
from installweek.sample import SAMPLE


@pytest.fixture(scope="module")
def web():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_sample_goes_through(web):
    assert web.get("/health").status_code == 200
    s = web.get("/api/sample").json()["territory"]
    a = web.post("/api/advise", json={"territory": s}).json()
    assert a["best"] == "Priya"
    t = web.post("/api/tables", json={"territory": s}).json()
    back = web.post("/api/parse", json=t).json()["territory"]
    assert web.post("/api/advise", json={"territory": back}).json()["plan"]["cost"] == a["plan"]["cost"]


def test_wrong_input_gets_one_plain_sentence(web):
    s = copy.deepcopy(SAMPLE)
    s["jobs"][0]["due"] = 99
    r = web.post("/api/advise", json={"territory": s})
    assert r.status_code == 422 and r.json()["error"].startswith("Jobs, row 1: due")
    r = web.post("/api/advise", json={"territory": SAMPLE, "who": "Marcus"})
    assert r.status_code == 422 and r.json()["error"] == "Marcus cannot take FRE-12. PLC level 1, needs 3."
    assert web.post("/api/advise", json={"territory": SAMPLE, "focus": "nope"}).status_code == 422
    assert "empty" in web.post("/api/parse", json={"people": "", "jobs": ""}).json()["error"]
    assert web.post("/api/parse", json={"people": "x" * 200_000, "jobs": ""}).status_code == 413
    assert web.post("/api/advise", content="{").status_code == 422


def test_two_visitors_do_not_meet(web):
    other = copy.deepcopy(SAMPLE)
    other["people"][0]["off"] = [1, 2, 3, 4]
    with ThreadPoolExecutor(6) as pool:
        out = list(pool.map(lambda t: web.post("/api/advise", json={"territory": t}).json()["best"],
                            [SAMPLE, other] * 4))
    assert out == ["Priya", "Elena"] * 4


def test_a_wrong_address_leads_back_to_the_planner(web):
    r = web.get("/old-link")
    assert r.status_code == 404 and '<a href="/">' in r.text
