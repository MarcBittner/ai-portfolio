from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from cutoff.main import app


@pytest.fixture(scope="module")
def web():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def body(web, **change):
    s = web.get("/api/sample").json()
    return {"config": s["config"], "sheet": s["sheet"], "incident": s["incident"]} | change


def test_sample(web):
    assert web.get("/health").status_code == 200
    r = web.post("/api/answer", json=body(web))
    assert r.status_code == 200 and [o["key"] for o in r.json()["options"]] == ["leave", "unplug", "smallest"]


@pytest.mark.parametrize("change,says", [
    ({"config": ""}, "no firewall policy"),
    ({"config": "hostname R1\n"}, "FortiOS"),
    ({"config": "config firewall policy\nedit 1\nset action accept\nnext\nend"}, "no interface network"),
    ({"sheet": "a: [1,"}, "Plant sheet, line"),
    ({"sheet": "[]"}, "systems, lines and needs"),
    ({"sheet": "- " * 5000}, "Plant sheet"),
    ({"sheet": "systems: 2024-99-99"}, "Plant sheet"),
    ({"incident": {"staff": 99}}, "staff"),
    ({"incident": {"states": {"ghost": "confirmed"}}}, "ghost"),
])
def test_wrong_input_gets_one_sentence(web, change, says):
    r = web.post("/api/answer", json=body(web, **change))
    assert r.status_code == 422 and says in r.json()["error"]


def test_too_much_text(web):
    assert web.post("/api/answer", json=body(web, config="#" * 2_000_000)).status_code == 413


def test_two_visitors_do_not_meet(web):
    a, b = body(web), body(web, incident={"states": {"jump2": "suspected"}})
    with ThreadPoolExecutor(6) as pool:
        out = list(pool.map(lambda x: web.post("/api/answer", json=x).json()["options"][2]["cut"], [a, b] * 4))
    assert out == [[10, 16, 24], [18]] * 4
