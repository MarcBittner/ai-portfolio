"""What a call says, worked out by hand sentence by sentence."""
from datetime import date

import pytest

from meetingcheck.reading import NeedSpeaker, read, turns_of, when

CALL = date(2027, 1, 7)  # a Thursday


def kinds(text, call=CALL):
    return [(f.kind, f.value) for f in read(turns_of(text), call)]


def has(text, kind):
    return any(k == kind for k, _ in kinds(text))


@pytest.mark.parametrize("phrase, expected", [
    ("until the end of September", date(2027, 9, 30)),
    ("before April", date(2027, 4, 1)),
    ("by the end of March", date(2027, 3, 31)),
    ("in September 2028", date(2028, 9, 1)),
    ("in three months", date(2027, 4, 7)),
    ("within 6 weeks", date(2027, 2, 18)),
    ("next quarter", date(2027, 4, 1)),
    ("this quarter", date(2027, 3, 31)),
    ("in Q3", date(2027, 7, 1)),
    ("end of Q2", date(2027, 6, 30)),
    ("next year", date(2028, 1, 1)),
    ("by the end of the year", date(2027, 12, 31)),
    ("for another two years", date(2029, 1, 7)),
    ("last March", None),
    ("it may work", None),
    ("we march on", None),
])
def test_spoken_dates_are_worked_out_from_the_day_of_the_call(phrase, expected):
    assert when(phrase, CALL) == expected


def test_a_month_already_past_means_next_year():
    assert when("until October", date(2027, 11, 3)) == date(2028, 10, 1)
    assert when("in January", CALL) == date(2027, 1, 7)  # this month: nothing earlier than the call


def test_the_reps_words_are_not_the_buyers_pain():
    assert not has("Rep: So you type every order by hand and lose ten hours a week?\nBuyer: Yeah, I guess so.", "pain")
    assert has("Rep: So you type every order by hand and lose ten hours a week?\nBuyer: Yeah, I guess so.", "pain_agreed")
    assert has("Rep: What happens to an order today?\nBuyer: Two of my people type them in by hand.", "pain")


@pytest.mark.parametrize("line, pain", [
    ("We don't make many mistakes really.", False),
    ("It's not a problem for us.", False),
    ("Does it catch errors?", False),
    ("Honestly it works fine.", False),
    ("We lose about four hours a day on it.", True),
    ("It costs us a full day every week.", True),
    ("Orders go out wrong and customers complain.", True),
    ("We can't keep up in spring.", True),
])
def test_pain_and_its_opposite(line, pain):
    assert has(f"Rep: How is that going?\nBuyer: {line}", "pain") is pain


def test_denied_pain_is_recorded():
    assert has("Rep: Is that a problem?\nBuyer: Honestly it works fine.", "pain_denied")


@pytest.mark.parametrize("line, expected", [
    ("I can sign that off myself.", ("decider_self", None)),
    ("That's my decision.", ("decider_self", None)),
    ("Our COO signs off on anything like this.", ("decider_other", "COO")),
    ("I'd have to run it by our finance director.", ("decider_other", "finance director")),
    ("That's not my call.", ("decider_other", "someone else")),
    ("I can approve small things, but the CFO decides on software.", ("decider_other", "CFO")),
])
def test_who_decides(line, expected):
    assert expected in kinds(f"Rep: Who decides on a tool like this?\nBuyer: {line}")


def test_small_things_do_not_make_the_buyer_the_decider():
    assert not has("Rep: Who decides?\nBuyer: I can approve small things, but the CFO decides on software.", "decider_self")


def test_a_clear_yes_answers_a_question_of_fact_but_a_guess_does_not():
    ask = "Rep: Are you the one who signs off on this?\nBuyer: "
    assert has(ask + "Yes.", "decider_self")
    assert not has(ask + "I guess, more or less.", "decider_self")


def test_the_decider_joins():
    assert has("Rep: Could the COO join us?\nBuyer: Yes, I'll bring her along.", "decider_joins")
    assert has("Rep: Could the COO join us?\nBuyer: She will join, I asked her.", "decider_joins")
    assert not has("Rep: Could the COO join us?\nBuyer: No, she can't join that day.", "decider_joins")


def test_timing_needs_a_plan_not_just_a_month():
    assert ("timing", date(2027, 4, 1)) in kinds("Buyer: We want this sorted before April.\nRep: Good.")
    assert ("timing", date(2027, 4, 1)) in kinds("Rep: When would you want it live?\nBuyer: April.")
    assert not has("Rep: Go on.\nBuyer: We lost two clerks in March.", "timing")


@pytest.mark.parametrize("line, end", [
    ("We're locked in with our current vendor until the end of September.", date(2027, 9, 30)),
    ("We just signed a two-year deal with someone.", date(2029, 1, 7)),
    ("Our contract runs out in March.", date(2027, 3, 1)),
    ("We signed a contract with another vendor.", None),
])
def test_a_running_contract(line, end):
    assert ("contract", end) in kinds(f"Rep: Do you use a tool today?\nBuyer: {line}")


def test_no_contract_is_no_blocker():
    assert not has("Rep: Any contract today?\nBuyer: No, we're not under contract with anyone.", "contract")
    assert not has("Rep: What do you do?\nBuyer: We are a contract packer for food brands.", "contract")


def test_company_size_is_not_the_size_of_a_team():
    assert ("size", 35) in kinds("Rep: How big are you?\nBuyer: We're down to about 35 people now.")
    assert ("size", 1200) in kinds("Rep: How big are you?\nBuyer: We have 1,200 employees.")
    assert not has("Rep: Who does it?\nBuyer: We have 4 people in order entry.", "size")


@pytest.mark.parametrize("line, agreed", [
    ("Yes, that works for me.", True),
    ("Tuesday at 10 works.", True),
    ("Maybe, I'll have to see.", False),
    ("Just send me some information.", False),
    ("Sure, send me the invite.", True),
    ("No, that doesn't work.", False),
])
def test_agreeing_to_a_time(line, agreed):
    assert has(f"Rep: Does Tuesday at 10 work for you?\nBuyer: {line}", "agreed") is agreed


def test_a_yes_without_a_time_is_no_meeting():
    assert not has("Rep: Shall we find some time?\nBuyer: Yes, sounds good.", "agreed")


def test_do_not_call_again():
    assert has("Rep: Hi.\nBuyer: Please take me off your list.", "opt_out")
    assert has("Rep: Hi.\nBuyer: We're really not interested.", "not_interested")


def test_labels_timestamps_and_wrapped_lines():
    t = turns_of("[00:03] SDR: Hi there.\n00:07 Prospect: Hello.\nstill me\n")
    assert [(x.who, x.text) for x in t] == [("rep", "Hi there."), ("buyer", "Hello. still me")]


def test_unknown_names_ask_who_the_rep_is():
    text = "Anna: Hi there.\nTom: We type orders by hand."
    with pytest.raises(NeedSpeaker) as e:
        turns_of(text)
    assert e.value.names == ["Anna", "Tom"]
    assert [x.who for x in turns_of(text, rep="Anna")] == ["rep", "buyer"]


def test_text_without_speakers_is_refused():
    with pytest.raises(ValueError):
        turns_of("We talked and it went well.")


@pytest.mark.parametrize("ask, line, expected", [
    ("Ok?", "How did you get my number? Don't call this number again.", ("opt_out", None)),
    ("Ok?", "I'm not interested right now, but call me in six months.", ("call_me", date(2027, 7, 7))),
    ("Ok?", "Try me again in September.", ("call_me", date(2027, 9, 1))),
    ("Ok?", "We're not looking at the moment, thanks.", ("not_interested", None)),
    ("Any tool now?", "We've just renewed with them for 12 months.", ("contract", date(2028, 1, 7))),
    ("Any tool now?", "We use one, and the renewal is in October.", ("contract", date(2027, 10, 1))),
    ("Does Thursday at 3pm work?", "That should be fine.", ("agreed", None)),
    ("Does Thursday at 3pm work?", "I don't see why not.", ("agreed", None)),
    ("Does Thursday at 3pm work?", "Thursday's bad, Friday at 3pm is better.", ("agreed", None)),
    ("Who decides?", "It's a joint decision between me and my partner.", ("decider_other", "partner")),
    ("How does it work today?", "Late payments eat up my whole Friday.", ("pain", None)),
    ("Is that true?", "Yes, it takes us two days to close the month.", ("pain", None)),
    ("Is that true?", "No, that's not something we struggle with.", ("pain_denied", None)),
])
def test_more_ways_to_say_it(ask, line, expected):
    assert expected in kinds(f"Rep: {ask}\nBuyer: {line}")


def test_call_me_in_six_months_is_not_a_no():
    assert not has("Rep: Ok?\nBuyer: I'm not interested right now, but call me in six months.", "not_interested")


@pytest.mark.parametrize("ask, line, wrong", [
    ("Could the COO join us?", "I will ask her to join.", "decider_joins"),
    ("Who decides?", "Me and the CFO.", "decider_self"),
    ("Who decides?", "I decide together with our CFO.", "decider_self"),
    ("How is that going?", "We used to have errors but we fixed that.", "pain"),
    ("How is that going?", "Sorry, I'm losing you.", "pain"),
    ("How is that going?", "The problem is I have a meeting now.", "pain"),
    ("Is there money for it?", "No budget problem.", "budget"),
    ("Does Tuesday at 10 work?", "Tuesday at 10 doesn't work, how about Wednesday at 11?", "agreed"),
])
def test_words_that_look_like_an_answer_but_are_none(ask, line, wrong):
    assert not has(f"Rep: {ask}\nBuyer: {line}", wrong)


@pytest.mark.parametrize("ask, line, expected", [
    ("Who decides?", "Me and the CFO.", ("decider_other", "CFO")),
    ("Any tool now?", "We're locked in, no way out until October.", ("contract", date(2027, 10, 1))),
    ("Any tool now?", "No, our contract ends in October.", ("contract", date(2027, 10, 1))),
    ("Ok?", "Don't call me.", ("opt_out", None)),
    ("Ok?", "Lose my number.", ("opt_out", None)),
    ("Still on for Tuesday?", "I need to cancel.", ("not_agreed", None)),
    ("Is the owner coming?", "The owner can't make it.", ("decider_absent", None)),
])
def test_a_refusal_or_blocker_is_heard(ask, line, expected):
    assert expected in kinds(f"Rep: {ask}\nBuyer: {line}")


def test_cancelling_a_contract_is_not_cancelling_the_meeting():
    assert not has("Rep: Go on.\nBuyer: We want to cancel our contract with them.", "not_agreed")
