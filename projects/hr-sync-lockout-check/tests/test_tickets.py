import json

import httpx
import pytest

from hrsync import check, sample, tickets

RULES = {"match": "number_email", "unknown": "suspend"}


@pytest.fixture
def ask():
    s = sample.load()
    r = check.evaluate(s["hr"], s["directory"], "2026-12-07", RULES, [])

    def f(target, chat=None, text=None):
        found = next(x for x in r["findings"] if x["target"].startswith(target))
        return tickets.read(found, s["tickets"] if text is None else text, "2026-12-07", chat)
    return f


def test_rules_find_the_name_change_and_quote_it(ask):
    a = ask("maya.lindqvist")
    assert a["source"] == "rules" and a["ticket"] == "HD-2467" and a["says"] == "same_person" and "Okafor" in a["quote"]


def test_newest_end_date_wins(ask):
    a = ask("dev.malhotra")
    assert (a["ticket"], a["says"], a["until"]) == ("HD-2580", "contractor", "2027-05-28")


def test_no_ticket_is_said_plainly(ask):
    assert ask("svc-expenses")["says"] == "nothing"
    assert ask("maya.lindqvist", text="")["says"] == "nothing"


def test_a_ticket_without_a_date_gives_no_date(ask):
    assert ask("carla.weiss")["until"] == ""


def reply(**kw):
    return lambda system, prompt: json.dumps(kw)


def test_good_model_answer_is_used(ask):
    a = ask("jorge.castillo", reply(ticket="HD-2588", says="contractor", until="2027-02-26",
                                    quote="We extended Jorge Castillo until 2027-02-26."))
    assert a["source"] == "model" and a["until"] == "2027-02-26"


@pytest.mark.parametrize("bad", [
    {"ticket": "HD-9999", "says": "contractor", "quote": "x", "until": ""},
    {"ticket": "HD-2588", "says": "contractor", "quote": "Jorge stays for ever.", "until": ""},
    {"ticket": "HD-2588", "says": "contractor", "quote": "We extended Jorge Castillo", "until": "2027-12-31"},
    {"ticket": "HD-2601", "says": "contractor", "quote": "Sam Reed starts on Monday", "until": ""},
    {"ticket": "HD-2588", "says": "approve", "quote": "We extended Jorge Castillo", "until": ""},
    {"ticket": "HD-2588", "says": "contractor", "quote": "", "until": ""},
])
def test_model_answer_that_the_ticket_does_not_back_is_dropped(ask, bad):
    a = ask("jorge.castillo", reply(**bad))
    assert a["source"] == "rules" and a["dropped"] and a["until"] == "2027-02-26"


def test_model_gone_or_talking_nonsense_falls_back(ask):
    def gone(system, prompt):
        raise httpx.ConnectError("refused")
    assert ask("jorge.castillo", gone)["source"] == "rules"
    assert ask("jorge.castillo", lambda s, p: "[1, 2]")["source"] == "rules"
    assert ask("jorge.castillo", lambda s, p: "sorry")["source"] == "rules"
