"""The verdict for a booked meeting, worked out by hand."""
from datetime import date

from meetingcheck.models import Call, Rule
from meetingcheck.sample import CALLS
from meetingcheck.verdict import check, week

GOOD = """Rep: What happens to an order when it comes in by email?
Buyer: Two people type every one in by hand.
Rep: Who decides on a tool like this?
Buyer: That's my decision.
Rep: When would you want it in place?
Buyer: Before April.
Rep: Does Tuesday at 10 work?
Buyer: Tuesday at 10 works."""


def call(text=GOOD, **over):
    base = dict(id="x", company="Acme", contact="Jo Bell", title="Operations manager", industry="Wholesale",
                region="United States", employees=200, invited=[], call_date=date(2027, 1, 7),
                meeting="Tue 12 Jan, 10:00", transcript=text)
    return Call(**(base | over))


def test_all_five_answers_in_the_buyers_words_is_ready():
    r = check(call(), Rule())
    assert r.verdict == "ready" and r.ask == []


def test_one_answer_the_rep_supplied_means_call_back():
    r = check(call(GOOD.replace("Two people type every one in by hand.", "Oh, it varies.")
                   .replace("What happens to an order when it comes in by email?", "You lose ten hours a week typing?")
                   .replace("Oh, it varies.", "Yeah, I guess.")), Rule())
    assert r.verdict == "callback"
    assert [a.key for a in r.ask] == ["pain"]
    assert next(f for f in r.facts if f.key == "pain").status == "only_agreed"


def test_decider_must_be_invited_or_said_to_join():
    text = GOOD.replace("That's my decision.", "Our COO signs off on that.")
    assert check(call(text), Rule()).verdict == "callback"
    assert check(call(text, invited=["COO"]), Rule()).verdict == "ready"
    joined = text + "\nRep: Could the COO join?\nBuyer: Yes, I'll bring her."
    assert check(call(joined), Rule()).verdict == "ready"


def test_contract_moves_the_meeting_to_three_months_before_its_end():
    text = GOOD + "\nRep: What do you use today?\nBuyer: We're locked in until the end of September."
    r = check(call(text), Rule())
    assert (r.verdict, r.call_again) == ("later", date(2027, 6, 30))
    # Nine months ahead is early enough to talk now.
    assert check(call(text), Rule(contract_lead_months=9)).verdict == "ready"


def test_contract_without_an_end_is_a_question():
    text = GOOD + "\nRep: What do you use today?\nBuyer: We signed a contract with another vendor."
    r = check(call(text), Rule())
    assert r.verdict == "callback" and [a.key for a in r.ask] == ["blocker"]
    answered = text + "\nRep: When does it end?\nBuyer: It ends in February."
    assert check(call(answered), Rule()).verdict == "ready"


def test_the_buyers_headcount_beats_the_crm():
    r = check(call(GOOD + "\nRep: How big are you now?\nBuyer: We're down to 35 people."), Rule())
    assert r.verdict == "release"
    assert r.crm_fixes == ["Employees: 200 in the CRM, 35 said on the call"]
    assert check(call(GOOD + "\nRep: How big?\nBuyer: We're down to 35 people."), Rule(min_employees=30)).verdict == "ready"


def test_start_date_too_far_away():
    r = check(call(GOOD.replace("Before April", "In November")), Rule())
    assert (r.verdict, r.call_again) == ("later", date(2027, 5, 1))  # November less six months


def test_denied_pain_later_in_the_call_wins():
    r = check(call(GOOD + "\nRep: So that hurts?\nBuyer: No, honestly it works fine."), Rule())
    assert r.verdict == "release"


def test_opt_out_beats_everything():
    r = check(call(GOOD + "\nRep: Great.\nBuyer: Actually, please don't call me again."), Rule())
    assert r.verdict == "stop" and r.ask == []


def test_a_switched_off_requirement_is_not_asked_for():
    text = GOOD.replace("Before April.", "No idea yet.")
    assert check(call(text), Rule()).verdict == "callback"
    assert check(call(text), Rule(need_timing=False)).verdict == "ready"


def test_the_sample_week_by_hand():
    w = week(CALLS, Rule())
    assert {r.id: r.verdict for r in w.reviews} == {
        "harrow": "ready", "ferro": "ready", "bexley": "callback", "norwick": "callback", "dunmore": "callback",
        "tallow": "later", "quill": "release"}
    assert (w.booked, w.ready, w.savable, w.target) == (7, 2, 3, 5)


def test_each_sample_answer_does_what_it_is_there_for():
    for c in CALLS:
        for a in check(c, Rule()).ask:
            good, bad = c.tries[a.key]
            fixed = c.model_copy(update={"transcript": f"{c.transcript}\nRep: {a.question}\nBuyer: {good}"})
            assert a.key not in [x.key for x in check(fixed, Rule()).ask], (c.id, a.key)
            worse = c.model_copy(update={"transcript": f"{c.transcript}\nRep: {a.question}\nBuyer: {bad}"})
            assert check(worse, Rule()).verdict != "ready", (c.id, a.key)


def test_a_question_asked_by_the_tool_never_counts_as_an_answer():
    for c in CALLS:
        for a in check(c, Rule()).ask:
            asked = c.model_copy(update={"transcript": f"{c.transcript}\nRep: {a.question}\nBuyer: Hm."})
            assert a.key in [x.key for x in check(asked, Rule()).ask]


def test_the_buyer_names_the_month_to_call_again():
    r = check(call(GOOD + "\nRep: Still fine?\nBuyer: Actually, call me again in September."), Rule())
    assert (r.verdict, r.call_again) == ("later", date(2027, 9, 1))


def test_pain_named_again_after_a_denial_counts():
    text = GOOD + "\nRep: So that hurts?\nBuyer: No, it works fine.\nRep: Even in spring?\nBuyer: We can't keep up in spring."
    r = check(call(text), Rule())
    assert r.verdict == "ready" and r.crm["Problem (buyer's words)"] == "We can't keep up in spring."


def test_a_later_cancellation_takes_back_the_yes():
    c = call(GOOD + "\nRep: Still on for Tuesday?\nBuyer: Sorry, I need to cancel.")
    r = check(c, Rule())
    assert r.verdict == "callback" and [a.key for a in r.ask] == ["time"]


def test_a_decider_who_drops_out_is_missing_again_even_when_invited():
    text = (GOOD.replace("That's my decision.", "Our COO signs off on that.")
            + "\nRep: Could the COO join?\nBuyer: Yes, I'll bring her.")
    assert check(call(text), Rule()).verdict == "ready"
    r = check(call(text + "\nRep: All set?\nBuyer: The COO can't make it.", invited=["COO"]), Rule())
    assert r.verdict == "callback" and [a.key for a in r.ask] == ["decider"]


def test_nobody_mentioning_a_contract_is_not_shown_as_a_yes():
    assert next(f for f in check(call(), Rule()).facts if f.key == "blocker").status == "not_heard"
