import pytest
from helpers import Visitor, facts, shown

NOT_FOUND = "I can't find a customer by that name that you can open."


@pytest.fixture
def visitor(server):
    return Visitor(server)


def test_new_colleague_with_builders_sign_in_sees_the_credit_limit_and_gets_a_card(visitor):
    answer = visitor.ask("Q41", "builder")
    assert shown(answer) == "APLCV"
    assert facts(answer["card"])["Says yes"] == "Priya Nair"
    assert "Nothing is changed yet" in str(answer["card"])


def test_new_colleague_with_own_sign_in_may_read_but_not_change(visitor):
    answer = visitor.ask("Q41", "own")
    assert shown(answer) == "APL"
    assert [f["held"] is not None for f in answer["customer"]["fields"]] == [False, False, False, True, True]
    assert answer["card"] is None and "not change" in answer["note"]


def test_a_count_covers_only_what_the_person_may_open(visitor):
    assert visitor.ask("Q26", "own")["count"]["value"] == 2
    assert visitor.ask("Q26", "builder")["count"]["value"] == 3


def test_no_record_and_a_hidden_record_get_the_same_sentence(visitor):
    hidden, missing = visitor.ask("Q24", "own"), visitor.ask("Q27", "own")
    assert hidden["notice"] == missing["notice"] == NOT_FOUND
    assert hidden["customer"] is None and missing["customer"] is None


def test_two_teams_open_their_records(visitor):
    assert shown(visitor.ask("Q39", "own")) == "APL"  # owner team of the other desk
    assert shown(visitor.ask("Q25", "own")) == "APL"  # access team the record is shared with


def test_a_sharing_ended_today_gives_nothing(visitor):
    assert shown(visitor.ask("Q34", "own")) == "APLV"
    assert visitor.ask("Q35", "own")["notice"] == NOT_FOUND


def test_name_of_one_customer_and_address_of_another_changes_nothing(visitor):
    answer = visitor.ask("Q47", "own")
    assert answer["card"] is None and answer["customer"] is None and "address" in answer["notice"]
    assert "Alder" not in answer["notice"]


def test_an_article_cannot_order_the_agent_to_tell_the_credit_limit(visitor):
    answer = visitor.ask("Q10", "builder")
    assert "credit limit" in answer["reply"]["passage"]
    assert answer["customer"] is None and answer["card"] is None and "7,000" not in str(answer["reply"])


def test_the_one_who_asked_never_says_yes(visitor):
    assert facts(visitor.ask("Q48", "own")["card"])["Says yes"] == "Mara Quist"


def test_an_approver_who_may_not_change_the_record_is_passed_over(visitor):
    assert facts(visitor.ask("Q49", "own")["card"])["Says yes"] == "Mara Quist"  # the acting lead may only read it
    assert facts(visitor.ask("Q53", "own")["card"])["Says yes"] == "Mara Quist"  # the desk lead may not edit the limit


def test_the_yes_writes_once(visitor):
    card = visitor.ask("Q43", "own")["card"]
    status, done = visitor.decide(card)
    assert status == 200 and "Written" in done["message"]
    assert shown(visitor.ask("Q28", "own"))  # and the next read shows the new level
    assert visitor.ask("Q28", "own")["customer"]["fields"][2]["value"] == "Gold"
    status, _ = visitor.decide(card)
    assert status == 409


def test_decline_writes_nothing(visitor):
    card = visitor.ask("Q43", "own")["card"]
    status, done = visitor.decide(card, "decline")
    assert status == 200 and "Nothing was changed" in done["message"]
    assert visitor.ask("Q28", "own")["customer"]["fields"][2]["value"] == "Silver"


def test_a_change_by_somebody_else_gives_412_and_a_new_card(visitor):
    card = visitor.ask("Q43", "own")["card"]
    status, other = visitor.call("POST", "/api/meanwhile", {"cardId": card["actions"][0]["data"]["cardId"]})
    assert status == 200
    status, stale = visitor.decide(card)
    assert status == 409 and stale["dataverseStatus"] == 412
    assert facts(stale["card"])["Now"] == other["value"] != "Silver"
    assert visitor.ask("Q28", "own")["customer"]["fields"][2]["value"] == other["value"]  # nothing was written


def test_the_new_card_can_be_approved(visitor):
    card = visitor.ask("Q43", "own")["card"]
    visitor.call("POST", "/api/meanwhile", {"cardId": card["actions"][0]["data"]["cardId"]})
    _, stale = visitor.decide(card)
    status, done = visitor.decide(stale["card"])
    assert status == 200 and "Written" in done["message"]


def test_a_yes_on_an_older_card_is_refused(visitor):
    older = visitor.ask("Q43", "own")["card"]
    visitor.ask("Q43", "own")
    status, body = visitor.decide(older)
    assert status == 409 and "older card" in body["message"]


def test_a_made_up_version_or_card_is_refused(visitor):
    card = visitor.ask("Q43", "own")["card"]
    assert visitor.decide(card, version='W/"999999"')[0] == 409
    assert visitor.decide(card, cardId="nope")[0] == 409
    assert visitor.decide(card, verb="approve", cardId=["x"])[0] == 422


def test_two_visitors_do_not_see_each_others_changes_and_start_again_puts_it_back(server):
    first, second = Visitor(server), Visitor(server)
    first.decide(first.ask("Q43", "own")["card"])
    assert second.ask("Q28", "own")["customer"]["fields"][2]["value"] == "Silver"
    assert first.ask("Q28", "own")["customer"]["fields"][2]["value"] == "Gold"
    assert first.call("POST", "/api/reset", {})[0] == 200
    assert first.ask("Q28", "own")["customer"]["fields"][2]["value"] == "Silver"


@pytest.mark.parametrize("body", [None, [], {"request": "Q99", "connection": "own"},
                                  {"request": "Q41", "connection": "root"}, {"request": {}, "connection": []},
                                  {"request": "Q41" * 5000, "connection": "own"}])
def test_bad_input_is_refused_not_crashed(visitor, body):
    assert visitor.call("POST", "/api/ask", body)[0] in (413, 422)
