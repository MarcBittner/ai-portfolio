import json

import httpx
import pytest
from fastapi.testclient import TestClient

from lastday import reader
from lastday.main import app
from lastday.reader import Task, check, read, read_by_rules

TODAY = "2027-01-11"
TASKS = [
    Task(id="articles", name="Clean-up of help articles"),
    Task(id="review", name="Security review of recordings"),
    Task(id="launch", name="Launch to gym customers"),
]
client = TestClient(app)


def one(text):
    r = read_by_rules(text, TASKS, TODAY)
    assert len(r.items) == 1, r
    return r.items[0]


@pytest.mark.parametrize("text, date", [
    ("The clean-up of help articles will now be ready on 29 January.", "2027-01-29"),
    ("The clean-up of help articles slips to January 29th.", "2027-01-29"),
    ("Clean-up of help articles: 2027-02-03, not 20 January.", "2027-02-03"),
    ("The clean-up of help articles moves from 20 January to 3 Feb.", "2027-02-03"),
    ("The clean-up of help articles is ready by 4 January 2028.", "2028-01-04"),
])
def test_a_new_date_is_read(text, date):
    i = one(text)
    assert (i.task, i.kind, i.date) == ("articles", "date", date)


def test_a_slip_in_days_or_weeks_is_read():
    assert (one("The security review of recordings slips by 4 days.").days) == 4
    assert (one("The security review of recordings is two weeks late.").days) == 10
    assert (one("The security review of recordings will be 3 days earlier.").days) == -3


def test_done_and_not_done():
    assert one("The security review of recordings is finished.").kind == "done"
    r = read_by_rules("The security review of recordings is not finished.", TASKS, TODAY)
    assert [i.kind for i in r.items] == ["vague"]


def test_a_worry_without_a_date_becomes_a_question():
    assert one("The clean-up of help articles may be a few days late.").kind == "vague"
    assert one("The security review of recordings is blocked.").kind == "vague"


def test_two_open_dates_are_not_guessed():
    assert one("The clean-up of help articles is ready on 20 January or 29 January.").kind == "vague"


def test_a_date_for_work_outside_the_list_is_left_out_and_said():
    r = read_by_rules("The office move is on 29 January.", TASKS, TODAY)
    assert r.items == [] and "office move" in r.left_out[0]


def test_an_impossible_date_is_not_a_date():
    assert read_by_rules("The clean-up of help articles is ready on 31 February.", TASKS, TODAY).items[0].kind == "vague"


GOOD = "The clean-up of help articles will now be ready on 29 January, not 20 January."


@pytest.mark.parametrize("claim", [
    {"task": "articles", "kind": "date", "date": "2027-01-28", "quote": GOOD},
    {"task": "articles", "kind": "date", "date": "2027-01-20", "quote": GOOD},
    {"task": "launch", "kind": "date", "date": "2027-01-29", "quote": GOOD},
    {"task": "rocket", "kind": "date", "date": "2027-01-29", "quote": GOOD},
    {"task": "articles", "kind": "done", "quote": GOOD},
    {"task": "articles", "kind": "days", "days": 9, "quote": GOOD},
    {"task": "articles", "kind": "date", "date": "2027-01-29", "quote": "The articles are ready on 29 January."},
    {"task": "articles", "kind": "date", "date": None, "quote": None},
    "articles",
])
def test_the_model_cannot_add_what_the_update_does_not_say(claim):
    r = check([claim], GOOD, TASKS, TODAY)
    assert r.items == [] and r.left_out


def test_model_rules_and_dead_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert read(GOOD, TASKS, TODAY).source == "rules"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    items = [{"task": "articles", "kind": "date", "date": "2027-01-29", "quote": GOOD}]

    class Reply:
        def __init__(self, content):
            self.content = content

        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": self.content}}]}

    monkeypatch.setattr(reader.httpx, "post", lambda *a, **k: Reply(json.dumps({"items": items})))
    r = read(GOOD, TASKS, TODAY)
    assert (r.source, r.items[0].date) == ("model", "2027-01-29")
    for junk in ("sorry", "{}", "[]", '{"items": 4}'):
        monkeypatch.setattr(reader.httpx, "post", lambda *a, j=junk, **k: Reply(j))
        assert read(GOOD, TASKS, TODAY).source == "rules"

    def dead(*a, **k):
        raise httpx.ConnectTimeout("dead")

    monkeypatch.setattr(reader.httpx, "post", dead)
    r = read(GOOD, TASKS, TODAY)
    assert r.source == "rules" and r.items[0].date == "2027-01-29"


def test_the_address_answers_and_refuses_in_words(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json() == {"ok": True}
    body = {"text": GOOD, "today": TODAY, "tasks": [t.model_dump() for t in TASKS]}
    r = client.post("/api/read", json=body)
    assert r.json()["items"][0]["date"] == "2027-01-29"
    assert r.headers["cache-control"] == "private, no-store"
    for bad in ({"text": ""}, {"today": "soon"}, {"tasks": []}):
        r = client.post("/api/read", json=body | bad)
        assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    assert client.post("/api/read", content=b"x" * 200_000).status_code == 413


def test_a_worry_that_names_no_work_is_shown_and_not_swallowed():
    r = read_by_rules("We may be a few days late.", TASKS, TODAY)
    assert r.items == [] and "names no work" in r.left_out[0]


@pytest.mark.parametrize("text", [
    "The clean-up of help articles will not be ready on 29 January.",
    "The clean-up of help articles cannot be ready by 20 January.",
    "The clean-up of help articles won't make 20 January.",
    "The clean-up of help articles will miss 20 January.",
    "We start the clean-up of help articles on 29 January.",
    "The clean-up of help articles is not 3 days late.",
    "Clean-up of help articles done in two weeks.",
])
def test_a_date_that_is_denied_or_a_start_is_not_taken_as_the_new_finish(text):
    assert one(text).kind == "vague"


def test_a_dead_model_is_given_up_after_a_few_seconds(monkeypatch):
    seen = {}

    def slow(*a, **k):
        seen.update(k)
        raise httpx.ConnectTimeout("dead")

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(reader.httpx, "post", slow)
    assert read(GOOD, TASKS, TODAY).source == "rules"
    assert seen["timeout"].connect <= 3
