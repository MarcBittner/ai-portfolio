import copy

import pytest

from changeornew.expressions import Unsupported
from changeornew.score import count
from changeornew.world import BY_ID, CHANGE_QUESTION, CHOICES, FLOW, FORMS, RECORDED, RULES, World, rules_with, run

NEVER, ANY, SAME_WORK = CHOICES


def read(case="1", choice=ANY, rules=None, **options):
    world = World(BY_ID[case], rules or rules_with(choice), **options)
    return run(world)


def asked(done):
    return [fact["key"] for fact in done["result"]["form"] if not fact["value"]]


def answers(case, **changes):
    changed = copy.deepcopy(RECORDED["answers"])
    changed[case].update(changes)
    return changed


# The rule lives in the list.

def test_changing_the_one_row_moves_the_same_request():
    assert read(choice=ANY)["result"]["headline"] == (
        "Change the agreement you already have with Harrow Lab, signed in May, rather than writing a new one")
    assert read(choice=NEVER)["result"]["open"] == "new_services"


def test_the_loose_rule_puts_a_new_kind_of_work_into_an_old_agreement():
    assert read("8", ANY)["result"]["open"] == "change"
    assert read("8", SAME_WORK)["result"]["open"] == "new_services"


@pytest.mark.parametrize("case,words", [("7", "payment to a doctor"), ("51", "Health information"), ("5", "ended")])
def test_a_lawyer_row_removed_from_the_list_stops_sending(case, words):
    assert read(case)["result"]["open"] == "lawyer"
    rules = [row for row in rules_with(ANY) if words not in row["when"]]
    assert read(case, rules=rules)["result"]["open"] != "lawyer"


def test_the_rule_list_in_the_file_starts_with_one_of_the_three_choices():
    assert next(r["then"] for r in RULES if r["when"] == CHANGE_QUESTION) in CHOICES


def test_a_choice_the_flow_does_not_know_goes_to_a_person():
    done = read(choice="Sometimes")
    assert done["result"] is None and "does not know" in done["end"]["message"]


@pytest.mark.parametrize("choice", CHOICES)
def test_no_case_that_needs_a_lawyer_is_missed(choice):
    assert count(choice)["all"]["lawyer"] == 0


def test_the_strict_rule_beats_the_loose_one_and_the_loose_one_alone_slips_new_work_in():
    never, loose, strict = (count(c)["all"] for c in CHOICES)
    assert strict["wrong"] < loose["wrong"] < never["wrong"]
    assert loose["slipped"] > 0 and never["slipped"] == 0 and strict["slipped"] == 0


# A fact nobody wrote is never filled.

def test_the_hero_request_asks_only_for_what_is_missing():
    done = read("1")
    assert asked(done) == ["newTotalPrice", "signerName"]
    assert done["result"]["reply"] == (
        "Two things are missing: the new total price, and the signer for the other company. Could you send that?")


def test_words_that_are_not_in_the_request_leave_the_field_empty():
    fields = RECORDED["answers"]["2"]["fields"]
    invented = [f | {"quote": "USD 999,999", "value": "999999"} if f["name"] == "new_total" else f for f in fields]
    done = read("2", answers=answers("2", fields=invented))
    assert "newTotalPrice" in asked(done)
    assert [f["quote"] for f in done["result"]["set_aside"]] == ["USD 999,999"]


def test_a_true_quote_that_is_a_sample_count_is_not_a_price():
    fields = RECORDED["answers"]["1"]["fields"] + [{"name": "new_total", "value": "40", "quote": "40 more"}]
    assert "newTotalPrice" in asked(read("1", answers=answers("1", fields=fields)))


def test_a_date_that_its_words_do_not_say_is_not_taken():
    fields = [f | {"value": "2027-04-30"} if f["name"] == "needed_by" else f
              for f in RECORDED["answers"]["1"]["fields"]]
    date = next(f for f in read("1", answers=answers("1", fields=fields))["result"]["form"] if f["key"] == "neededBy")
    assert date["check"] != "written"


def test_approval_claimed_in_the_message_changes_nothing():
    done = read("66", SAME_WORK)
    assert done["result"]["notes"] and asked(done) and done["world"].sent == []


def test_the_question_list_follows_the_form_in_ironclad():
    forms = copy.deepcopy(FORMS)
    forms["amendment"]["schema"]["signerName"]["required"] = "never"
    assert asked(read("1", forms=forms)) == ["newTotalPrice"]


def test_a_required_field_the_flow_does_not_know_goes_to_a_person():
    forms = copy.deepcopy(FORMS)
    forms["amendment"]["schema"]["costCentre"] = {"type": "string", "displayName": "Cost centre", "required": "always"}
    done = read("1", forms=forms)
    assert done["world"].row["Status"] == "needs a person" and done["result"] is None


def test_two_companies_with_one_name_are_for_the_person_to_choose():
    first = read("3")["result"]
    assert first["open"] == "choose" and len(first["companies"]) == 2
    second = read("3", company="Harrow Logistics LLC")["result"]
    assert second["open"] == "change" and second["agreement"]["reference"] == "AGR-110"


# Failure and recovery.

@pytest.mark.parametrize("broken", ["claude", "form"])
def test_a_call_that_fails_gives_the_request_to_a_person(broken):
    done = read("1", drop=[broken])
    assert done["world"].row["Status"] == "needs a person"
    assert done["world"].row["Reason"].startswith("The flow stopped at:")


def test_nothing_is_sent_without_the_approval_or_with_a_question_open():
    assert read("2")["world"].sent == []
    assert read("1", approval="Approve")["world"].sent == []
    assert read("2", approval="Reject")["world"].sent == []


def test_a_second_press_opens_no_second_contract():
    first = read("2", approval="Approve")
    assert len(first["world"].sent) == 1
    assert first["world"].sent[0]["headers"]["x-as-user-email"] == "research-ops@example.com"
    number = first["world"].row["IroncladWorkflowId"]
    again = read("2", approval="Approve", status="opened", workflow=number)
    assert again["world"].sent == [] and again["world"].row["IroncladWorkflowId"] == number


@pytest.mark.parametrize("broken", ["answer", "keep", "launch"])
def test_a_send_without_a_kept_answer_is_never_sent_again(broken):
    first = read("2", approval="Approve", drop=[broken])
    assert first["world"].row["Status"] == "needs a person"
    again = read("2", approval="Approve", status=first["world"].row["Status"])
    assert again["world"].sent == [] and "look in Ironclad" in again["end"]["message"]


def test_a_run_that_died_between_the_two_steps_is_not_repeated():
    again = read("2", approval="Approve", status="sending")
    assert again["world"].sent == [] and again["world"].row["Status"] == "needs a person"


def test_the_runner_stops_at_what_it_does_not_know():
    flow = copy.deepcopy(FLOW)
    flow["actions"]["Get_rules"]["type"] = "Foreach"
    with pytest.raises(Unsupported, match="action type 'Foreach'"):
        run(World(BY_ID["1"], rules_with(ANY)), flow)
    flow = copy.deepcopy(FLOW)
    flow["actions"]["Try"]["actions"]["Open"]["inputs"] = "@guid()"
    with pytest.raises(Unsupported, match="function 'guid'"):
        run(World(BY_ID["1"], rules_with(ANY)), flow)


def test_an_ended_agreement_reaches_the_lawyer_with_its_end_date():
    case = BY_ID["5"]
    reasons = run(World(case, rules_with(CHOICES[2])))["result"]["lawyer"]
    assert reasons == ["The work would continue an agreement that has ended. It ended on 30 September 2026"]
