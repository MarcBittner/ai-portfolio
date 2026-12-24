import json
from datetime import date

import pytest

from promisedesk import notes

AS_OF = date(2027, 1, 4)
CAT = {
    "markets": [{"id": "kz", "name": "Kazakhstan"}, {"id": "uz", "name": "Uzbekistan"}],
    "languages": [{"id": "ru", "name": "Russian"}, {"id": "kk", "name": "Kazakh"}, {"id": "uz", "name": "Uzbek"}],
    "systems": [{"id": "crm", "name": "CRM"}, {"id": "erp", "name": "ERP"}, {"id": "telephony", "name": "Telephony (SIP)"},
                {"id": "loyalty", "name": "Loyalty points"}],
}
EN = """Customer: Walnut Grocers
Call on 12 January 2027. Supermarkets in Kazakhstan.
Agent should answer in Kazakh and Russian. Chat first, voice can come in a second release.
Connect our CRM; no ERP needed.
Must be live by 26 March 2027. Contract $150,000 a year, late penalty $3,500 per week."""
RU = """Клиент: Ореховый Базар
Магазины в Узбекистане. Нужен чат на узбекском и русском, голос можно позже.
Данные только на своих серверах.
Запуск до 15 апреля. Договор 120 тыс. долларов в год."""


def ids(out, kind, when="first"):
    return sorted(i["id"] for i in out["items"] if i["kind"] == kind and i["when"] == when)


def test_rules_read_an_english_call():
    out = notes.by_rules(EN, CAT, AS_OF)
    f = {k: v["value"] for k, v in out["fields"].items()}
    assert f == {"name": "Walnut Grocers", "market": "kz", "askedDate": "2027-03-26", "value": 150000, "penaltyPerWeek": 3500}
    assert ids(out, "language") == ["kk", "ru"]
    assert ids(out, "channel") == ["chat"] and ids(out, "channel", "later") == ["voice"]
    assert ids(out, "system") == ["crm"]


def test_rules_read_a_russian_call_and_find_the_year():
    out = notes.by_rules(RU, CAT, AS_OF)
    f = {k: v["value"] for k, v in out["fields"].items()}
    assert f == {"name": "Ореховый Базар", "market": "uz", "askedDate": "2027-04-15", "value": 120000, "hosting": "customer-site"}
    assert ids(out, "language") == ["ru", "uz"]
    assert ids(out, "channel") == ["chat"] and ids(out, "channel", "later") == ["voice"]


def test_a_name_the_visitor_added_to_the_catalogue_is_found():
    assert ids(notes.by_rules("Link to loyalty points", CAT, AS_OF), "system") == ["loyalty"]


def test_country_and_language_are_not_confused():
    out = notes.by_rules("Shops in Uzbekistan, Kazakh speakers", CAT, AS_OF)
    assert out["fields"]["market"]["value"] == "uz" and ids(out, "language") == ["kk"]


def test_without_rules_out_only_what_follows_it():
    out = notes.by_rules("Wants a voicebot in Uzbek without Russian", CAT, AS_OF)
    assert ids(out, "language") == ["uz"] and ids(out, "channel") == ["voice"]


def test_a_name_ends_with_its_sentence():
    f = notes.by_rules("Customer: X-Bank. They want chat in Kazakh.", CAT, AS_OF)["fields"]
    assert f["name"]["value"] == "X-Bank"
    assert notes.by_rules("Customer: St. Anna Clinic", CAT, AS_OF)["fields"]["name"]["value"] == "St. Anna Clinic"


def test_nothing_is_guessed():
    out = notes.by_rules("They were friendly. Budget 40 000 000 тенге.", CAT, AS_OF)
    assert out["fields"] == {} and out["items"] == []
    assert any("not converted" in m for m in out["dropped"])


@pytest.mark.parametrize("text,want", [
    ("live by 2027-03-15", "2027-03-15"), ("live by 15.03.2027", "2027-03-15"), ("go live March 15", "2027-03-15"),
    ("launch 1 January", "2028-01-01"), ("запуск 3 мая 2027", "2027-05-03"), ("live by 31.02.2027", None), ("we met on 5 March 2027 and 6 March 2027", None)])
def test_dates(text, want):
    got = notes.by_rules(text, CAT, AS_OF)["fields"].get("askedDate")
    assert (got and got["value"]) == want


def answer(**over):
    base = {
        "name": {"value": "Walnut Grocers", "quote": "Customer: Walnut Grocers"},
        "market": {"value": "kz", "quote": "Supermarkets in Kazakhstan"},
        "asked_date": {"value": "2027-03-26", "quote": "Must be live by 26 March 2027"},
        "value": {"value": 150000, "quote": "Contract $150,000 a year"},
        "penalty_per_week": {"value": 3500, "quote": "late penalty $3,500 per week"},
        "languages": [{"id": "kk", "quote": "answer in Kazakh and Russian"}, {"id": "ru", "quote": "answer in Kazakh and Russian"}],
        "channels": [{"id": "chat", "quote": "Chat first"}, {"id": "voice", "quote": "voice can come in a second release", "later": True}],
        "systems": [{"id": "crm", "quote": "Connect our CRM"}],
    }
    return json.dumps(base | over)


def read(reply):
    return notes.read(EN, CAT, AS_OF, chat=lambda system, prompt: (reply, "test model"))


def test_a_good_model_answer_is_used_and_named():
    out = read("```json\n" + answer() + "\n```")
    assert out["source"] == "model" and out["label"] == "test model" and out["dropped"] == []
    assert ids(out, "channel", "later") == ["voice"]


def test_a_quote_that_is_not_in_the_notes_is_dropped():
    out = read(answer(systems=[{"id": "crm", "quote": "Connect our CRM"}, {"id": "erp", "quote": "ERP is a must"}]))
    assert ids(out, "system") == ["crm"]
    assert any("ERP is a must" in m for m in out["dropped"])


def test_a_real_quote_that_says_something_else_is_dropped():
    out = read(answer(market={"value": "uz", "quote": "Supermarkets in Kazakhstan"},
                      asked_date={"value": "2027-02-26", "quote": "Must be live by 26 March 2027"},
                      value={"value": 950000, "quote": "Contract $150,000 a year"}))
    f = out["fields"]
    assert (f["market"]["value"], f["askedDate"]["value"], f["value"]["value"]) == ("kz", "2027-03-26", 150000)
    assert {f["market"]["by"], f["askedDate"]["by"], f["value"]["by"]} == {"rules"}
    assert len(out["dropped"]) == 3


def test_a_part_the_customer_ruled_out_stays_out():
    out = read(answer(systems=[{"id": "erp", "quote": "no ERP needed"}]))
    assert "erp" not in ids(out, "system") and "crm" in ids(out, "system")


def test_what_the_model_missed_is_added_from_the_rules():
    out = read(answer(languages=[{"id": "ru", "quote": "Kazakh and Russian"}]))
    assert ids(out, "language") == ["kk", "ru"]
    assert next(i for i in out["items"] if i["id"] == "kk")["by"] == "rules"


@pytest.mark.parametrize("reply", ["", "Sure! Here is the deal.", "[]", '{"languages": 5}', '{"name": "x", "languages": [1, null]}'])
def test_a_useless_answer_falls_back_to_rules(reply):
    out = read(reply)
    assert out["source"] == "rules" and out["fields"]["market"]["value"] == "kz"


def test_a_model_that_is_down_falls_back_to_rules():
    def down(system, prompt):
        raise OSError("refused")

    out = notes.read(EN, CAT, AS_OF, chat=down)
    assert out["source"] == "rules" and "could not be reached" in out["note"]
    assert notes.read(EN, CAT, AS_OF, chat=None)["source"] == "rules"


def test_a_no_after_the_part_still_rules_it_out():
    assert ids(notes.by_rules("Chat yes, email no.", CAT, AS_OF), "channel") == ["chat"]


def test_later_needs_words_that_say_so():
    out = read(answer(systems=[{"id": "crm", "quote": "Connect our CRM", "later": True}]))
    assert ids(out, "system") == ["crm"] and ids(out, "channel", "later") == ["voice"]
