import json

import httpx
import pytest
from fastapi.testclient import TestClient

from itemdesk import ai
from itemdesk.items import check, parse, terms_of
from itemdesk.main import MAX_BODY, SAMPLE, SETS, app

client = TestClient(app)
TERMS = terms_of(SETS["green-belt"]["terms"])
ITEMS = {i.id: i for i in parse((SAMPLE / "green-belt.txt").read_text())}
GOOD_19 = {"stem": "Which entry in a control plan tells the process owner what to do after a signal?",
           "options": ["All steps of the reaction plan", "The name of the measure", "The sample size", "The upper control limit"], "key": "A"}


def says(data):
    return lambda system, prompt: (json.dumps(data), "test model")


def test_a_good_draft_is_shown_as_the_models(monkeypatch):
    item = ITEMS["GB-08"]
    draft = {"stem": "What does a Gage R&R study tell the team?", "key": "B", "options": [
        "How far the mean is off target", "How much variation comes from the instrument", "How many defects reach the customer", "How long the process takes"]}
    got = ai.draft(item, TERMS, chat=says(draft))
    assert got["by"] == "model" and got["label"] == "test model" and check(got["item"], TERMS).state == "confirm"


@pytest.mark.parametrize(("item", "change", "why"), [
    ("GB-05", {"stem": "A process runs at 6,210 DPMO. What is its sigma level?"}, "still has a fault"),
    ("GB-05", {"stem": "A billing process runs at 66,807 DPMO. What is its sigma level with the 1.5 sigma shift?", "options": ["1.0", "1.5", "3.0", "4.5"]}, "changed the numbers"),
    ("GB-05", {"stem": "A billing process runs at 6,210 DPMO. What is its sigma level with the 1.5 sigma shift?", "key": "B"}, "still has a fault"),
    ("GB-02", {"options": ["Supplier", "Output", "Budget", "Customer"], "stem": "Which of these is NOT a column of a SIPOC diagram?"}, "what the right answer says"),
    ("GB-19", GOOD_19 | {"stem": "Who signs the charter of a project?"}, "asks a different question"),
])
def test_a_draft_that_moves_the_item_is_turned_down(item, change, why):
    old = ITEMS[item]
    got = ai.draft(old, TERMS, chat=says({"stem": old.stem, "options": old.options, "key": old.key} | change))
    assert got["by"] == "rules" and why in got["why"]


@pytest.mark.parametrize("answer", ["no json", "{}", '{"stem": "x", "options": ["1"], "key": "A"}', '{"stem": "x", "options": 4, "key": "A"}'])
def test_an_answer_that_is_no_item_falls_back_to_the_rules(answer):
    got = ai.draft(ITEMS["GB-05"], TERMS, chat=lambda s, p: (answer, "m"))
    assert got["by"] == "rules" and got["why"] == "The model gave no usable answer" and got["did"]


def test_a_dead_model_address_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    got = client.post("/api/repair", json={"item": ITEMS["GB-05"].text()}).json()
    assert got["by"] == "rules" and got["why"] == "The model gave no usable answer" and got["item"]["state"] == "clean"


def test_a_dying_connection_does_not_keep_a_slot():
    def dies(system, prompt):
        raise httpx.ReadTimeout("late")
    for _ in range(6):
        assert ai.draft(ITEMS["GB-05"], TERMS, chat=dies)["why"] == "The model gave no usable answer"


def body(**more):
    s = SETS["green-belt"]
    return {"text": (SAMPLE / s["file"]).read_text(), "terms": s["terms"], "need": s["need"], "least": s["least"], "hours": 1.5} | more


def test_the_guided_path_over_http(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    first = client.post("/api/check", json=body())
    assert first.headers["cache-control"] == "private, no-store" and first.json()["plan"]["minutes"] == 120
    old = ITEMS["GB-05"].text()
    got = client.post("/api/repair", json={"item": old, "terms": body()["terms"]}).json()
    assert got["by"] == "rules" and got["changed"] and got["why"] == "No model is connected"
    text = body()["text"].replace(old, got["item"]["text"])
    again = client.post("/api/check", json=body(text=text)).json()
    assert again["plan"]["minutes"] == 105 and again["plan"]["ready"] == 8


def test_a_confirmation_holds_for_the_text_that_was_read():
    text = ITEMS["GB-01"].text()
    ready = client.post("/api/check", json=body(confirmed={"GB-01": text})).json()
    assert ready["items"][0]["state"] == "clean" and ready["plan"]["ready"] == 8
    changed = body()["text"].replace("A) Project charter", "A) Team charter")
    assert client.post("/api/check", json=body(text=changed, confirmed={"GB-01": text})).json()["items"][0]["state"] == "confirm"


def test_a_confirmation_cannot_cover_a_fault():
    text = ITEMS["GB-19"].text()
    got = client.post("/api/check", json=body(confirmed={"GB-19": text})).json()
    assert next(i for i in got["items"] if i["id"] == "GB-19")["state"] == "rewrite"


@pytest.mark.parametrize("change", [{"text": ""}, {"text": "x"}, {"need": {}}, {"need": {"A": -1}}, {"hours": -1}, {"least": {"Apply": 99}}, {"terms": "x"},
                                    {"minutes": {"edit": -5}}, {"text": None}])
def test_input_that_cannot_be_used_is_a_422_with_a_sentence(change):
    r = client.post("/api/check", json=body(**change))
    assert r.status_code == 422 and isinstance(r.json()["detail"], str) and r.json()["detail"].endswith(".")


def test_limits_and_health():
    assert client.post("/api/check", content=b" " * (MAX_BODY + 1)).status_code == 413
    assert client.get("/health").json() == {"status": "ok"}
