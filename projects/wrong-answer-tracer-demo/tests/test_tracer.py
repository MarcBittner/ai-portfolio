import pytest
from fastapi.testclient import TestClient

from tracer.api import app
from tracer.data import QUESTIONS
from tracer.pipeline import DEFAULTS, FIXED

client = TestClient(app)


def trace(q="Q1", **change):
    return client.post("/api/trace", json={"question": q, "config": {**FIXED, **change}}).json()


def stages(found):
    return {f["stage"] for f in found["faults"]}


@pytest.mark.parametrize("q", [q["id"] for q in QUESTIONS])
def test_repaired_settings_are_clean(q):
    assert trace(q)["faults"] == []


@pytest.mark.parametrize("change,q,stage", [
    ({"lookup": "first"}, "Q1", "lookup"),
    ({"chunk": "note", "k": 1}, "Q1", "retrieval"),
    ({"reviewed_only": False}, "Q2", "retrieval"),
    ({"prompt": "v1"}, "Q3", "drafting"),
    ({"shorten": True}, "Q2", "post-processing"),
])
def test_one_broken_setting_is_charged_to_its_step(change, q, stage):
    found = trace(q, **change)
    assert found["stage"] == stage and stages(found) == {stage}


def test_compare_blocks_a_change_that_makes_a_question_worse():
    more = client.post("/api/compare", json={"after": {**DEFAULTS, "k": 4}}).json()
    assert more["worse"] and more["decision"] == "do not ship"
    repaired = client.post("/api/compare", json={"after": FIXED}).json()
    assert repaired["decision"] == "ship" and repaired["better"] == len(QUESTIONS)


def test_own_sentence():
    ask = lambda t: client.post("/api/sentence", json={"text": t}).json()
    assert ask("In adults, eating more fiber is associated with a higher share of Bifidobacterium.")["problems"] == []
    assert any("claims more" in p for p in ask("In adults, eating more fiber causes a higher share of Bifidobacterium.")["problems"])
    assert ask("Coffee cures everything.")["problems"] == ["no reviewed note says this"]
    assert ask("Your Bifidobacterium is 6.8 percent, within the lab range of 3 to 15.")["problems"]


def test_bad_input_and_pages():
    assert client.post("/api/trace", json={"question": "Q1", "config": {"k": 3}}).status_code == 422
    assert client.post("/api/trace", json={"question": "nope"}).status_code == 422
    assert client.post("/api/sentence", json={"text": ""}).status_code == 422
    assert client.get("/health").json() == {"ok": True}
    assert "Why was this answer wrong?" in client.get("/").text
