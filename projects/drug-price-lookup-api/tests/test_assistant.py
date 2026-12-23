from datetime import date

import pytest

from drugref import assistant, db, handlers

DAY = date(2026, 12, 15)
GOOD = "Arvelix list price is $3,380.00 per unit, effective 2026-07-01, from list-price-2026-07.csv."


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db.load()


def ask(reply, role="member_services", question="What is the price of Arvelix?"):
    return assistant.answer(role, question, DAY, chat=lambda *a: (reply, "model-x"))


def test_known_answers_all_pass():
    out = assistant.run_checks()
    assert out["passed"] == out["total"] == 7


def test_known_answers_fail_when_a_model_invents_a_price():
    out = assistant.run_checks(live=True, chat=lambda *a: ("It costs $1.00.", "model-x"))
    assert all("$1.00" not in r["answer"] for r in out["results"])


def test_a_matching_model_reply_is_shown():
    got = ask(GOOD)
    assert (got["answer"], got["written_by"]) == (GOOD, "model-x")


@pytest.mark.parametrize("reply,why", [
    (GOOD.replace("3,380", "3,300"), "not in the record"),
    (GOOD + " The net price is lower.", "not approved"),
    (GOOD.replace("2026-07-01", "July 1"), "cannot be checked"),
    (GOOD.replace(", from list-price-2026-07.csv", ""), "source file"),
    (GOOD + " That is 38 percent under net.", "cannot be checked"),
])
def test_a_reply_that_strays_from_the_record_is_replaced(reply, why):
    got = ask(reply)
    assert got["written_by"] == "Template from the record" and why in got["note"]


def test_model_is_not_given_a_question_about_a_field_the_role_cannot_see():
    got = ask("anything", question="What is the net price of Arvelix?")
    assert "limited to pharmacy analysts" in got["answer"] and "2,105.40" not in got["answer"]


def test_model_outage_falls_back_to_the_record():
    def down(*a):
        raise OSError("down")
    got = assistant.answer("analyst", "Price of Arvelix?", DAY, chat=down)
    assert got["note"] == "Model unavailable" and "$3,380.00" in got["answer"]


def test_terraform_declares_every_route():
    tf = (db.HERE.parents[1] / "infra" / "main.tf").read_text()
    for (method, path), handler in handlers.ROUTES.items():
        assert f'"{method} {path}"' in tf and handler.__name__ in tf


def test_known_answers_accept_an_amount_written_without_a_comma():
    reply = GOOD.replace("3,380", "3380")
    out = assistant.run_checks(live=True, chat=lambda *a: (reply, "model-x"))
    assert out["results"][0]["passed"]
