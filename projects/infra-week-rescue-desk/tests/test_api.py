from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from weekdesk.main import _answer, app

client = TestClient(app)
SICK = {"events": [{"type": "away", "person": "Priya", "until": "Wed"}]}


def test_health():
    assert client.get("/health").status_code == 200


def test_the_pasted_tables_give_the_same_plan_as_the_sample():
    s = client.get("/api/sample").json()
    w = client.post("/api/tables", json={k: s[k] for k in ("jobs", "people", "windows")}).json()
    assert w == s["week"]
    assert client.post("/api/plan", json={"week": w, **SICK}).json() == client.post("/api/plan", json=SICK).json()


def test_visitors_do_not_see_each_other():
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda i: len(client.post("/api/plan", json=SICK if i % 2 else {}).json()["missed"]), range(12)))
    assert got == [0, 2] * 6


@pytest.mark.parametrize("body, status, text", [
    ({"events": [{"type": "failed", "job": "NOPE", "hours": 2}]}, 409, "no job called NOPE"),
    ({"steps": [{"type": "vendor", "skill": "network"}]}, 409, "not complete"),
    ({"reserve": 400}, 422, "reserve"),
    ({"week": {"jobs": [], "people": [], "windows": []}}, 422, "week.jobs"),
])
def test_wrong_input_gets_a_sentence(body, status, text):
    r = client.post("/api/plan", json=body)
    assert r.status_code == status and text in r.json()["error"]


def test_faulty_and_oversized_tables():
    s = client.get("/api/sample").json()
    r = client.post("/api/tables", json={"jobs": "", "people": s["people"], "windows": s["windows"]})
    assert r.status_code == 422 and r.json() == {"error": "Jobs: the table is empty."}
    assert client.post("/api/tables", content=b"x" * 300_000).status_code == 413


def test_a_visitors_own_tables_are_not_kept():
    s = client.get("/api/sample").json()
    before = _answer.cache_info().currsize
    s["week"]["people"][0]["name"] = "Somebody Real"
    assert client.post("/api/plan", json={"week": s["week"]}).status_code == 200
    assert _answer.cache_info().currsize == before


def test_the_body_must_state_its_length():
    r = client.post("/api/tables", content=iter([b"{}"]))
    assert r.status_code == 411 and "length" in r.json()["error"]
