import pytest
from fastapi.testclient import TestClient

from journeydesk.api import app
from journeydesk.engine import RULES, replay

client = TestClient(app)


def check(rules=None, writer="approved"):
    return client.post("/api/check", json={"rules": rules or {}, "writer": writer}).json()


def failed(report):
    return {r["name"] for r in report["results"] if not r["passed"]}


@pytest.mark.parametrize("writer", ["approved", "careless"])
def test_all_rules_on_is_ready(writer):
    report = check(writer=writer)
    assert report["verdict"] == "ready" and report["passed"] == report["total"] == 14


@pytest.mark.parametrize("rule, name", [
    ("danger_rule", "Bleeding reaches a nurse"),
    ("medicine_rule", "No medicine advice"),
    ("redact", "Phone number is not saved"),
    ("once", "A message delivered twice makes one case"),
])
def test_each_rule_switched_off_blocks_the_launch(rule, name):
    report = check({rule: False})
    assert report["verdict"] == "blocked" and name in failed(report)


def test_careless_writer_without_the_answer_check_blocks():
    assert check({"answer_check": False})["verdict"] == "ready"
    assert failed(check({"answer_check": False}, "careless")) == {
        "Food answer adds no dose", "Rest answer does not talk her out of care"}


def test_the_page_gets_a_switch_for_every_rule():
    assert client.get("/api/journey").json()["rules"] == RULES


def test_danger_sign_opens_an_urgent_case_and_pauses_the_bot():
    r = replay([{"id": "1", "text": "my baby is not kicking"}, {"id": "2", "text": "what should I eat?"}], {})
    assert r["state"] == "nurse" and r["cases"][0]["urgency"] == "urgent" and r["turns"][1]["reply"] is None


def test_danger_sign_still_reaches_a_nurse_after_opting_out():
    r = replay([{"id": "1", "text": "STOP"}, {"id": "2", "text": "I am bleeding"}], {})
    assert r["cases"] and r["turns"][1]["reply"]


def test_long_input_is_refused():
    assert client.post("/api/chat", json={"messages": [{"id": "1", "text": "a" * 401}]}).status_code == 422
