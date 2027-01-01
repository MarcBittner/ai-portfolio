from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from rescuedesk import main

client = TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture
def raw():
    return client.get("/api/sample").json()


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_review_then_apply_gives_the_announced_result(raw):
    r = client.post("/api/review", json={"plan": raw}).json()
    moved = client.post("/api/apply", json={"plan": raw, "moves": r["recommended"]["moves"]}).json()["plan"]
    again = client.post("/api/review", json={"plan": moved, "promise": r["promise"]}).json()
    assert {p["id"]: p["chance"] for p in again["promises"]} == r["recommended"]["chances"]


def test_two_visitors_do_not_see_each_other(raw):
    """The server keeps no plan: the same question has the same answer whatever others ask in between."""
    other = {**raw, "hold_at": 60}
    first = client.post("/api/review", json={"plan": raw}).json()
    with ThreadPoolExecutor(4) as pool:
        out = list(pool.map(lambda p: client.post("/api/review", json={"plan": p}).json(), [raw, other, raw, other]))
    assert out[0] == first == out[2]
    assert out[1]["holds"] and not first["holds"]


@pytest.mark.parametrize("path, body, words", [
    ("/api/review", {}, "plan"),
    ("/api/review", {"plan": {"today": "2027-01-11"}}, "people"),
    ("/api/apply", {"plan": "sample", "moves": [{"kind": "cut", "item": "zz"}]}, "does not fit"),
    ("/api/apply", {"plan": "sample", "moves": [{"kind": "slip", "handover": "events", "days": 900}]}, "days"),
    ("/api/apply", {"plan": "sample", "moves": [{"kind": "drop table"}]}, "kind"),
    ("/api/import", {"plan": "sample", "text": "hello", "today": "2027-01-11"}, "column"),
])
def test_wrong_input_gets_one_plain_sentence(path, body, words, raw):
    if body.get("plan") == "sample":
        body = {**body, "plan": raw}
    r = client.post(path, json=body)
    assert r.status_code == 422
    assert words in r.json()["error"] and len(r.json()["error"]) < 900


def test_broken_json_and_a_huge_body_are_refused():
    assert client.post("/api/review", content=b"{", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/review", content=b"x" * (main.MAX_BODY + 1)).status_code == 413


def test_numbers_that_are_not_numbers_are_refused(raw):
    import json
    raw["items"][0]["days"] = float("nan")
    r = client.post("/api/review", content=json.dumps(raw and {"plan": raw}))
    assert r.status_code == 422


def test_a_full_queue_says_so_and_recovers(raw, monkeypatch):
    monkeypatch.setattr(main, "LONGEST_WAIT", 0.05)
    with main.turn:
        r = client.post("/api/review", json={"plan": raw})
    assert r.status_code == 429 and "again" in r.json()["error"]
    assert client.post("/api/review", json={"plan": raw}).status_code == 200


def test_unknown_addresses_do_not_answer_with_the_page():
    assert client.get("/api/nothing").status_code == 404
