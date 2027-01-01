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
    ("/api/review", {"plan": []}, "not a plan saved from this page"),
    ("/api/review", {"plan": {"today": "2027-01-11"}}, "The squad is missing"),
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


def test_a_plan_without_its_optional_lists_comes_back_complete(raw):
    """A plan written by hand may leave lists out. The page reads all of them, so the answer carries the full plan."""
    short = {k: v for k, v in raw.items() if k not in ("decisions", "handovers", "past_handovers", "support", "history")}
    short["items"] = [{k: v for k, v in i.items() if k not in ("handover", "after", "cut")} for i in raw["items"]]
    short["people"] = [{"name": p["name"]} for p in raw["people"]]
    back = client.post("/api/review", json={"plan": short}).json()["plan"]
    assert back.keys() == raw.keys()
    assert back["handovers"] == [] and back["items"][0]["after"] == [] and back["people"][0]["away"] == []
    assert client.post("/api/review", json={"plan": raw}).json()["plan"] == raw


@pytest.mark.parametrize("where, value, words", [
    (("items", 0, "days"), 0, "Work, in order, row 1, days left: must be above 0."),
    (("items", 1, "title"), "", "Work, in order, row 2, work: is empty."),
    (("items", 0, "title"), "x" * 5000, "Work, in order, row 1, work: is longer than 120 characters."),
    (("promises", 2, "due"), "", "Promised dates, row 3, date: needs a date."),
    (("people", 0, "away"), [{"start": "", "end": "2027-01-12"}], "The squad, row 1, days away, row 1, from: needs a date."),
    (("hold_at",), 200, "A date holds from (%): must be at most 95."),
    (("support_share",), 2, "Support duty takes (% of a day): must be at most 100."),
    (("items",), [], "Work, in order: needs at least 1 row."),
])
def test_a_wrong_field_is_named_as_the_page_names_it(where, value, words, raw):
    place = raw
    for key in where[:-1]:
        place = place[key]
    place[where[-1]] = value
    assert client.post("/api/review", json={"plan": raw}).json()["error"] == words


def test_a_mistyped_address_leads_to_the_page():
    r = client.get("/nope", follow_redirects=False)
    assert (r.status_code, r.headers.get("location")) == (307, "/")
