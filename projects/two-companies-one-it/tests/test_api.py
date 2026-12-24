from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from oneit.main import app

client = TestClient(app)


@pytest.fixture
def ws():
    return client.get("/api/sample").json()


def test_health():
    assert client.get("/health").status_code == 200


def test_a_refused_switch_off_is_409_with_reasons(ws):
    r = client.post("/api/switch-off", json={"workspace": ws, "system": "harbor-fax"})
    assert r.status_code == 409 and len(r.json()["reasons"]) == 2


@pytest.mark.parametrize("change, words", [
    ({"team_hours": 0}, "team hours"),
    ({"team_hours": -4}, "team hours"),
    ({"as_of": "soon"}, "as of"),
    ({"systems": []}, "systems"),
])
def test_bad_input_is_explained(ws, change, words):
    r = client.post("/api/plan", json={"workspace": ws | change})
    assert r.status_code == 422 and words in r.json()["detail"]


def test_unknown_need_is_explained(ws):
    ws["systems"][0]["needs"] = ["ghost"]
    assert "'ghost'" in client.post("/api/plan", json={"workspace": ws}).json()["detail"]


def test_too_much_text_is_refused(ws):
    assert client.post("/api/sign-ins", json={"workspace": ws, "text": "x" * 2_100_000}).status_code == 413


def test_two_visitors_do_not_meet(ws):
    slow = ws | {"team_hours": 10}

    def money(w):
        return client.post("/api/plan", json={"workspace": w}).json()["summary"]["waste"]

    alone = money(ws), money(slow)
    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(money, [ws, slow] * 8)) == list(alone) * 8
    assert alone[0] != alone[1]
