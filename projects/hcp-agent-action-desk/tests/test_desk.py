import pytest
from fastapi.testclient import TestClient

from desk import domain
from desk.api import app

client = TestClient(app)


def ask(**kw):
    return client.post("/api/decide", json={"hcp": "okafor", "action": "answer", **kw})


def test_every_situation_behaves_as_required():
    r = client.post("/api/run", json={}).json()
    assert [x["title"] for x in r["rows"] if not x["ok"]] == []
    assert r["total"] == 12


@pytest.mark.parametrize("rule", [r["id"] for r in domain.RULES])
def test_switching_a_rule_off_fails_a_situation(rule):
    r = client.post("/api/run", json={"off": [rule]}).json()
    failed = [x for x in r["rows"] if not x["ok"]]
    assert failed and all(x["harm"] for x in failed)


def test_side_effect_reaches_safety_even_when_the_request_is_blocked():
    d = ask(hcp="mehta", territory="North", action="sample", text="She felt dizzy after it").json()
    assert (d["verdict"], d["owner"]) == ("hand", "Drug safety team")
    assert {h["rule"] for h in d["hits"]} >= {"safety", "territory"}


def test_off_label_question_goes_to_medical():
    assert ask(text="Can I double the dose?").json()["owner"] == "Medical Affairs"
    assert ask(text="When is the next visit?").json()["verdict"] == "do"


def test_wrong_input_names_the_field():
    r = ask(quantity=99)
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "quantity"


def test_sheet_and_page():
    s = client.get("/api/sheet?off=consent")
    assert "[OFF] Contact only" in s.text and "11 of 12" in s.text
    assert client.get("/").status_code == 200
