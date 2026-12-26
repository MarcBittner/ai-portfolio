import random
from collections import Counter
from math import comb

import pytest

from openvisits import inputs, week
from openvisits.board import Board, State, Step
from openvisits.chance import expected, largest_wave, outcome, yes_chances
from openvisits.reading import by_rules, settle

# --- chance, worked by hand


def test_no_history_makes_every_count_equally_likely():
    # uniform share: 0, 1 .. n yes each have the chance 1 / (n + 1)
    assert yes_chances(3, 0, 0, 5) == pytest.approx([.25, .25, .25, .25, 0, 0])


def test_one_text_uses_the_share_with_one_yes_and_one_no_added():
    # 3 yes of 14 gives (3 + 1) / (14 + 2) = 0.25
    assert expected(14, 3) == 0.25
    assert yes_chances(1, 14, 3, 1) == pytest.approx([.75, .25])


def test_two_reasons_are_added_up():
    # one text at 1/2 and one at 1/4: none 3/8, one 4/8, two 1/8
    got = outcome(Counter(a=1, b=1), {"b": (14, 3)}, 1)
    assert got["too_many"] == pytest.approx(1 / 8)
    assert got["yes"] == pytest.approx(3 / 4)
    assert got["turned_away"] == pytest.approx(1 / 8)  # two yes for one visit, one goes without
    assert got["empty"] == pytest.approx(3 / 8)


def test_a_long_history_comes_near_the_plain_binomial():
    n, p = 10, 0.2
    assert yes_chances(n, 1_000_000, 200_000, 3)[2] == pytest.approx(comb(n, 2) * p**2 * (1 - p) ** 8, abs=1e-4)


def test_wave_size_by_hand():
    # No history, 2 visits: chance of 3 or more yes from n texts is (n - 2) / (n + 1): 3 texts 25%, 4 texts 40%, 5 texts 50%
    assert [largest_wave(["a"] * 9, {}, 2, x) for x in (.10, .25, .40, .49, .50)] == [2, 3, 4, 4, 5]
    assert largest_wave(["a"] * 9, {}, 0, .5) == 0
    assert largest_wave([], {}, 3, .1) == 0


def test_a_short_history_gives_a_smaller_wave_than_a_long_one_with_the_same_share():
    assert largest_wave(["a"] * 99, {"a": (10, 2)}, 5, .1) < largest_wave(["a"] * 99, {"a": (1000, 200)}, 5, .1)


# --- the board

CUSTOMERS = "id,name,trade,reason,value_usd,days_waiting,last_texted_days,opted_out,open_complaint,next_visit\n"
VISITS = "visit,day,window,trade,technician\nV1,Tue,8-12,heating,Ravi\nV2,Wed,12-4,heating,June\nV3,Thu,8-12,heating,Ravi\n"


def person(i, reason="maintenance", value=100, wait=10, last="", stop="no", bad="no", visit="", trade="heating"):
    return f"{i},Name {i},{trade},{reason},{value},{wait},{last},{stop},{bad},{visit}\n"


def state(people, log=(), visits=VISITS, history="trade,reason,texts,yes\n", **rules):
    return State(customers=CUSTOMERS + "".join(people), visits=visits, history=history, log=list(log),
                 rules={"limit_percent": 10, "keep": {"heating": 1}, "order": ["estimate", "maintenance"], "gap_days": 30} | rules)


def wave(*ids):
    return Step(kind="wave", ids=list(ids))


def say(board, i, text, model=None):
    step = board.answer(i, text, settle(text, model))
    board.apply(step)
    return step


def test_who_may_not_be_texted_and_the_order_of_the_rest():
    b = Board(state([person("A", value=50), person("B", value=90), person("C", "estimate", 10), person("D", stop="yes"), person("E", bad="yes"),
                     person("F", visit="2026-10-09"), person("G", last="29"), person("H", last="30"), person("I", trade="solar")]))
    assert [c["id"] for c in b.ranked("heating")] == ["C", "H", "B", "A"]
    why = {p["id"]: p["why"] for p in b.view()["people"] if p["status"] == "not"}
    assert set(why) == set("DEFGI") and "gap is 30" in why["G"] and "solar" in why["I"]


def test_kept_visits_and_offers_leave_fewer_to_give():
    b = Board(state([person(x) for x in "ABCD"], [wave(*"ABCD")]))
    assert b.to_fill("heating") == 2  # 3 open, 1 kept
    assert say(b, "A", "Yes, Tuesday morning works").visit == "V1"
    offered = say(b, "B", "sure, what times do you have")
    assert offered.result == "offered" and "Wed 12-4 or Thu 8-12" in offered.say
    assert say(b, "C", "yes please, any time").result == "line"  # the last one is offered to B, the other is kept
    assert say(b, "B", "the first one").visit == "V2"
    assert say(b, "D", "yes, Thursday").result == "line"


def test_the_same_time_is_never_given_twice():
    b = Board(state([person("A"), person("B")], [wave("A", "B")], keep={}))
    say(b, "A", "Tuesday please")
    second = say(b, "B", "Tuesday please")
    assert second.result == "offered" and second.say.startswith("That time is not open. We have Wed 12-4")
    with pytest.raises(inputs.InputError, match="not open"):
        b.apply(Step(kind="reply", id="B", result="booked", visit="V1"))


def test_the_first_one_means_the_first_that_was_offered():
    b = Board(state([person("A"), person("B")], [wave("A", "B")], keep={}))
    assert "Tue 8-12 or Wed 12-4 or Thu 8-12" in say(b, "A", "sure").say
    say(b, "B", "Tuesday please")  # B takes what A was offered first
    again = say(b, "A", "the first one is fine")
    assert again.result == "offered" and again.say == "That time was just taken. We have Wed 12-4 or Thu 8-12. Which one works?"
    assert say(b, "A", "the second one").visit == "V3"


def test_picking_without_an_offer_is_asked_again():
    b = Board(state([person("A")], [wave("A")]))
    assert say(b, "A", "the first one is fine").result == "offered"


def test_a_booked_homeowner_can_move_or_stop_and_frees_the_visit():
    b = Board(state([person("A")], [wave("A")]))
    say(b, "A", "Tuesday please")
    assert say(b, "A", "Sorry, Wednesday is better").visit == "V2"
    assert b.visits["V1"]["by"] == "" and b.visits["V2"]["by"] == "A"
    say(b, "A", "maybe later, changed my mind")
    assert all(not v["by"] for v in b.visits.values())


def test_asking_for_a_time_that_is_gone_keeps_the_booking():
    b = Board(state([person("A"), person("B")], [wave("A", "B")], keep={}))
    say(b, "A", "Tuesday please")
    say(b, "B", "Wednesday please")
    assert say(b, "A", "could you make it Wednesday?").result == "offered"
    assert b.visits["V1"]["by"] == "A" and b.people["A"]["status"] == "booked"


def test_a_technician_out_frees_nobody_else_and_asks_the_homeowner_again():
    b = Board(state([person("A"), person("B")], [wave("A")]))
    say(b, "A", "Tuesday please")
    b.apply(Step(kind="out", visit="V1"))
    assert b.people["A"]["status"] == "moved" and b.to_fill("heating") == 0  # 2 open, 1 kept, 1 owed to A
    assert say(b, "A", "Wednesday then").visit == "V2"


def test_a_person_keeps_the_conversation_until_the_office_is_done():
    b = Board(state([person("A")], [wave("A")]))
    assert say(b, "A", "I smell gas").urgent
    later = say(b, "A", "yes, Tuesday please")
    assert (later.result, later.urgent, b.visits["V1"]["by"]) == ("person", True, "")
    b.apply(Step(kind="handled", id="A"))
    assert not b.people["A"]["urgent"] and say(b, "A", "yes, Tuesday please").visit == "V1"


def test_only_a_no_gives_a_booked_visit_back():
    b = Board(state([person("A")], [wave("A")]))
    say(b, "A", "Tuesday please")
    assert say(b, "A", "how much is it?").result == "person" and b.visits["V1"]["by"] == "A"
    b.apply(Step(kind="handled", id="A"))
    assert b.people["A"]["status"] == "booked"
    assert "Tue 8-12 stays booked" in say(b, "A", "STOP").say and b.visits["V1"]["by"] == "A"


def test_after_stop_the_agent_does_not_start_again():
    b = Board(state([person("A")], [wave("A")]))
    say(b, "A", "STOP")
    assert say(b, "A", "ok, Tuesday then").result == "person"


def test_a_homeowner_whose_technician_is_out_gets_new_times_first():
    s = state([person("A")], [wave("A"), Step(kind="reply", id="A", text="Tuesday", result="booked", visit="V1"), Step(kind="close"), Step(kind="out", visit="V1")])
    talk = next(t for t in week.replies(s)["board"]["talks"] if t["id"] == "A")
    assert [bool(x["text"]) for x in talk["talk"]] == [True, False, False, True]
    assert "Ravi is out on Tue 8-12" in talk["talk"][1]["say"] and talk["visit"] == "Wed 12-4"


def test_silence_counts_as_no_and_the_shares_learn():
    history = "trade,reason,texts,yes\nheating,maintenance,8,2\n"
    b = Board(state([person(x) for x in "ABC"], [wave("A", "B", "C")], history=history))
    say(b, "A", "yes, Tuesday")
    assert b.known("heating") == {"maintenance": (8, 2)}
    b.apply(Step(kind="close"))
    assert b.known("heating") == {"maintenance": (11, 3)}
    say(b, "B", "yes, Wednesday")  # late, and still counted
    assert b.known("heating") == {"maintenance": (11, 4)}


def test_no_second_wave_before_the_answers_and_nobody_twice():
    with pytest.raises(inputs.InputError, match="no answers yet"):
        Board(state([person("A"), person("B")], [wave("A"), wave("B")]))
    with pytest.raises(inputs.InputError, match="may not get"):
        Board(state([person("A")], [wave("A"), Step(kind="close"), wave("A")]))
    with pytest.raises(inputs.InputError, match="Step 1"):
        Board(state([person("A")], [wave("Z")]))


def test_sample_numbers_of_the_first_screen():
    v = Board(State(**inputs.sample())).view()
    assert [(t["trade"], t["due"], t["fill"], t["wave"]) for t in v["trades"]] == [("heating", 80, 5, 11), ("plumbing", 38, 2, 5)]
    assert sum(t["all"]["turned_away"] for t in v["trades"]) == pytest.approx(6.63, abs=.01)


def test_weeks_of_waves_seldom_promise_too_much():
    """Homeowners with a true share drawn from what the history allows, 2,000 weeks of three waves."""
    dice, over, base = random.Random(3), 0, Board(State(**inputs.sample()))
    for _ in range(2000):
        known, ranked, fill, yes_all = base.known("heating"), [c["reason"] for c in base.ranked("heating")], 5, 0
        true = {r: dice.betavariate(y + 1, t - y + 1) for r, (t, y) in known.items()}
        for _ in range(3):
            n = largest_wave(ranked, known, fill, .10)
            for r in ranked[:n]:
                hit = dice.random() < true[r]
                yes_all += hit
                known[r] = (known[r][0] + 1, known[r][1] + hit)
            ranked, fill = ranked[n:], 5 - yes_all
        over += yes_all > 5
    assert over / 2000 < .20  # each wave has its own 10%, so a week of three may reach more than 10%
    print(over / 2000)


# --- reading a reply

@pytest.mark.parametrize("text,intent", [
    ("STOP", "stop"), ("please stop", "stop"), ("Stop by Tuesday morning", "visit"), ("stop texting me", "stop"), ("wrong number", "stop"),
    ("I smell gas near the furnace", "person"), ("the CO detector keeps beeping, Tuesday?", "person"), ("yes but how much is it", "person"),
    ("No thanks", "no"), ("no problem, Tuesday works", "visit"), ("No, Tuesday works better", "person"), ("Not Tuesday, any other day", "visit"),
    ("Please no more texts", "stop"), ("opt out", "stop"), ("take my number off your list", "stop"), ("can you stop please", "stop"), ("please go away", "stop"),
    ("I don't want this, ok?", "no"), ("no heating at all", "person"), ("ok I will sue you", "person"), ("ok but can I pay monthly", "person"),
    ("hm", "unclear"), ("yes", "visit"), ("Is this a robot?", "person"), ("we already had it done", "no"),
])
def test_rules_read(text, intent):
    assert by_rules(text).intent == intent


@pytest.mark.parametrize("text,day,part,hour,any_time", [
    ("Tuesday at 2", "Tue", "", 14, False), ("weds after lunch", "Wed", "afternoon", 0, False), ("9am tues", "Tue", "", 9, False),
    ("Tuesday or Wednesday morning", "", "", 0, False), ("I have 3 units, thursday", "Thu", "", 0, False), ("12pm Fri", "Fri", "", 12, False),
    ("whenever you can", "", "", 0, True), ("thurs, between morning and afternoon", "Thu", "", 0, False),
    ("I am free Wed", "Wed", "", 0, False), ("tues am", "Tue", "morning", 0, False), ("Wed 12-4", "Wed", "", 12, False), ("Tue 8-12 please", "Tue", "", 8, False),
    ("I have 2-3 units, thursday", "Thu", "", 0, False), ("Yes but Tuesday is better", "Tue", "", 0, False),
    ("I can't make either", "", "", 0, False), ("Tuesday but not in the morning", "", "", 0, False),
])
def test_rules_read_the_time(text, day, part, hour, any_time):
    r = by_rules(text)
    assert (r.day, r.part, r.hour, r.any_time) == (day, part, hour, any_time)


def test_not_a_day():
    r = by_rules("Can't do Tuesday, Wednesday is fine")
    assert (r.day, r.not_days) == ("Wed", ["Tue"])


def test_a_time_the_homeowner_refuses_is_not_booked():
    b = Board(state([person("A")], [wave("A")], keep={}))
    say(b, "A", "sure")
    for text in ("not the first one", "either is bad, I can't", "none of those, whenever I am back", "Tuesday but not in the morning"):
        assert say(b, "A", text).result == "offered", text


def test_every_day_but_one():
    assert by_rules("any day but Tuesday").not_days == ["Tue"]


def test_yes_to_a_single_offer_books_it():
    b = Board(state([person("A")], [wave("A"), Step(kind="out", visit="V1"), Step(kind="offer", id="A", offer=["Wed 12-4"], say="We have Wed 12-4. Does that work?")], keep={}))
    assert say(b, "A", "yes, that works").visit == "V2"
    b = Board(state([person("A")], [wave("A"), Step(kind="offer", id="A", offer=["Wed 12-4"])], keep={}))
    assert say(b, "A", "ok, what else do you have").result == "offered"


def test_typing_an_offered_time_back_books_it():
    b = Board(state([person("A")], [wave("A")], visits=VISITS + "V4,Wed,8-12,heating,June\n", keep={}))
    say(b, "A", "sure")
    assert say(b, "A", "Wed 12-4").visit == "V2"


def test_stop_does_not_hide_a_danger():
    b = Board(state([person("A"), person("B")], [wave("A", "B")]))
    say(b, "A", "I smell gas")
    assert say(b, "A", "STOP").result == "stopped" and b.people["A"]["urgent"]
    b.apply(Step(kind="handled", id="A"))
    assert (b.people["A"]["status"], b.people["A"]["urgent"]) == ("stopped", False)
    both = say(b, "B", "stop texting me, the basement is flooded")
    assert (both.result, both.urgent) == ("stopped", True) and "call you right away" in both.say


@pytest.mark.parametrize("text", ["STOP", "how much is it?", "I smell gas"])
def test_the_agent_stays_silent_when_a_technician_is_out_and_a_person_has_the_talk(text):
    b = Board(state([person("A")], [wave("A")], keep={}))
    say(b, "A", "Tuesday please")
    say(b, "A", text)
    b.apply(Step(kind="out", visit="V1"))
    p = b.people["A"]
    assert (p["status"], p["visit"], p["talk"][-1]["say"]) == ("person", "", "") and "Tue 8-12" in p["talk"][-1]["note"]
    assert b.to_ask() == [] and p["urgent"] == (text == "I smell gas")
    b.apply(Step(kind="handled", id="A"))
    assert (say(b, "A", "yes, Wednesday").result == "person") == (text == "STOP")


def test_why_names_what_put_a_homeowner_in_this_place():
    b = Board(state([person("A", value=90, wait=20), person("B", value=90, wait=5), person("C", "estimate", 10), person("D", value=50), person("E", value=50)], limit_percent=50))
    why = {p["id"]: p["why"] for p in b.view()["people"]}
    assert why["C"].startswith("Number 1 of ") and why["C"].endswith("estimate comes first in your order")
    assert why["A"].endswith("maintenance comes next in your order")
    assert why["B"].endswith("same worth as Name A, shorter wait")
    assert why["D"].endswith("worth less than Name B")
    assert why["E"].endswith("same worth and wait as Name D")


def test_the_model_cannot_overrule_the_careful_cases():
    assert settle("I smell gas, can you come Tuesday", {"intent": "visit", "day": "Tue", "quote": "Tuesday"}).urgent
    assert settle("stop texting me", {"intent": "visit"}).intent == "stop"
    assert settle("no thanks", {"intent": "visit"}).intent == "person"
    assert settle("yes tuesday", {"intent": "stop"}).intent == "stop"  # more careful than the rules is allowed


def test_the_model_may_read_more_but_must_quote_the_time():
    r = settle("hump day arvo suits me", {"intent": "visit", "day": "Wed", "part": "afternoon", "quote": "hump day arvo"})
    assert (r.intent, r.day, r.part) == ("visit", "Wed", "afternoon")
    r = settle("yes", {"intent": "visit", "day": "Wed", "part": "afternoon", "quote": "Wednesday"})
    assert (r.day, r.part) == ("", "") and "not in the text" in r.note
    r = settle("Tuesday but not in the morning", {"intent": "visit", "day": "Tue", "part": "afternoon", "quote": "Tuesday but not in the morning"})
    assert (r.day, r.part, r.note) == ("Tue", "afternoon", "")
    r = settle("yes tuesday", {"intent": "visit", "day": "Wed", "quote": "tuesday"})
    assert r.day == "" and "asks again" in r.note
    assert settle("yes", {"intent": "sing"}).intent == "person"
    assert settle("hm", None).intent == "person"


# --- the sample week

def run_week(everyone, waves):
    s, all_steps = State(**inputs.sample()), []
    for _ in range(waves):
        for do in (lambda s: week.send(s, everyone), week.replies):
            got = do(s)
            all_steps += [Step(**x) for x in got["steps"]]
            s = s.model_copy(update={"log": list(all_steps)})
    return got["board"]


def test_text_all_leaves_homeowners_without_a_visit():
    got = Counter(t["status"] for t in run_week(True, 1)["talks"])
    assert (got["booked"], got["line"]) == (7, 6)


def test_three_waves_fill_the_board_and_turn_nobody_away():
    board = run_week(False, 3)
    got = Counter(t["status"] for t in board["talks"])
    assert (got["booked"], got["line"], len(board["talks"])) == (7, 0, 33)
    assert all(t["fill"] == 0 for t in board["trades"])


@pytest.mark.parametrize("bad,why", [
    ("", "is empty"), ("id,name\n1,2", "no column trade"), (CUSTOMERS + person("A") + person("A"), "there twice"),
    (CUSTOMERS + person("A", value="12.5"), "line 2, value_usd"), (CUSTOMERS + "A,B\n", "not as many values"), (CUSTOMERS, "no rows"),
    (CUSTOMERS + person("A", stop="maybe"), "yes or no"),
])
def test_wrong_tables_are_refused_in_words(bad, why):
    with pytest.raises(inputs.InputError, match=why):
        inputs.table("customers", bad)


def test_windows():
    rows = inputs.table("visits", "visit,day,window,trade,technician\nA,tuesday,8-12,Heating,\nB,Wed,12-4,heating,X\n")
    assert [(r["day"], r["window"], r["trade"]) for r in rows] == [("Tue", (8, 12), "heating"), ("Wed", (12, 16), "heating")]
    with pytest.raises(inputs.InputError, match="window such as"):
        inputs.table("visits", "visit,day,window,trade,technician\nA,Tue,noon,heating,\n")
