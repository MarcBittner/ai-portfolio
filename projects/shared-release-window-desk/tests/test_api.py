import copy
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from windowdesk.main import app

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def space():
    return client.get("/api/sample").json()


def go(space, **kw):
    return [s["id"] for s in client.post("/api/assess", json={"space": space, **kw}).json()["plan"]["go"]]


def test_the_whole_evening(space):
    assert client.get("/health").status_code == 200
    first = client.post("/api/assess", json={"space": space}).json()
    assert first["queue_breaks"] == 5 and len(first["plan"]["go"]) == 5
    back = client.post("/api/recover", json={"space": space, "applied": [], "failed": "CHG-302", "clock": 25}).json()
    assert back["undo"][0]["id"] == "CHG-302"
    assert "CHG-301" not in go(space, applied=back["applied"], out=["CHG-302"], clock=back["clock"])


def test_two_visitors_do_not_see_each_other(space):
    other = copy.deepcopy(space)
    other["changes"] = other["changes"][1:2]
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(go, [space, other] * 4))
    assert answers == [go(space), ["CHG-302"]] * 4


@pytest.mark.parametrize("edit, says", [
    (lambda s: s["window"].update(minutes=0), "window minutes"),
    (lambda s: s["window"].update(start="25:00"), "window start"),
    (lambda s: s["changes"].append(s["changes"][0]), "Two changes are called CHG-301"),
    (lambda s: s["clusters"][0].update(live="kind: ["), "Live state of aks-prod-weu"),
    (lambda s: s["clusters"][0].update(version="latest"), "Live state of aks-prod-weu"),
    (lambda s: s["changes"][0].update(id="a b"), "changes 0 id"),
])
def test_bad_input_is_refused_with_a_reason(space, edit, says):
    edit(space)
    answer = client.post("/api/assess", json={"space": space})
    assert answer.status_code == 422 and says in answer.json()["error"]


def test_unknown_ids_and_large_bodies(space):
    body = {"space": space, "applied": ["CHG-999"]}
    assert client.post("/api/assess", json=body).status_code == 422
    assert client.post("/api/recover", json={"space": space, "failed": "nope"}).status_code == 422
    assert client.post("/api/assess", content=b"x" * 1_100_000).status_code == 413
