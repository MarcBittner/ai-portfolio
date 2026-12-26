import copy

import pytest

from raidontime.prompt import LIVE, BadTemplate, check, names_in, render, values_for, write
from raidontime.rules import assess
from raidontime.sample import ORDERS

COUNT = LIVE.replace("{{runs_in_history}}", "{{runs_that_count}}")
FINISH = COUNT + "\nExpected finish: {{finish_estimate}}"
STATE = FINISH + "\nState of the game data: {{pull_state}}"


def wrong(template):
    out = []
    for order in ORDERS:
        facts = assess(copy.deepcopy(order))
        status, reply = write(template, values_for(order, facts))
        if check(status, reply, facts):
            out.append(order["id"])
    return out


def test_each_placeholder_fixes_its_own_kind_of_wrong_reply():
    assert wrong(LIVE) == ["A-1042", "A-1038", "W-2214", "A-1051", "A-1040", "W-2210", "C-3307"]
    assert wrong(COUNT) == ["A-1038", "W-2214", "A-1051", "A-1040"]
    assert wrong(FINISH) == ["A-1051"]
    assert wrong(STATE) == []


def test_state_without_a_finish_estimate_still_promises_late_orders():
    assert wrong(COUNT + "\n{{pull_state}}") == ["A-1038", "W-2214", "A-1040"]


def test_the_writer_reads_only_what_the_prompt_holds():
    order = ORDERS[0]
    status, reply = write("{{order_title}}", values_for(order, assess(order)))
    assert status == "cannot_confirm" and "2" not in reply.replace(order["title"], "")


def test_render_fills_every_placeholder_and_refuses_unknown_ones():
    order = ORDERS[0]
    text = render(STATE, values_for(order, assess(order)))
    assert "{{" not in text and "Mon 21 Dec 21:30 UTC" in text
    with pytest.raises(BadTemplate, match="runs_done"):
        names_in("Runs: {{runs_done}}")
    with pytest.raises(BadTemplate):
        names_in("  ")


def test_a_value_that_looks_like_a_placeholder_is_not_filled_again():
    order = copy.deepcopy(ORDERS[0]) | {"question": "{{pro_log_count}}"}
    assert render("{{customer_question}}", values_for(order, assess(order))) == "{{pro_log_count}}"


def facts(id):
    return assess(copy.deepcopy(next(o for o in ORDERS if o["id"] == id)))


@pytest.mark.parametrize("id,status,reply,part", [
    ("A-1042", "done", "All 3 clears are done.", "says the order is done"),
    ("A-1042", "on_time", "You have 3 of 3 clears.", "3 of 3"),
    ("A-1042", "on_time", "Three of three are in.", "3 of 3"),
    ("A-1042", "on_time", "Good news, your order is complete!", "words"),
    ("A-1042", "on_time", "2 left to go.", "2 left"),
    ("A-1042", "on_time", "Done by Friday.", "Fri"),
    ("A-1042", "on_time", "It finishes Mon 21 Dec 19:00 UTC.", "19:00"),
    ("A-1038", "on_time", "2 of 3 done.", "says it is on time"),
    ("A-1038", "late", "2 of 3 done, and you are on track.", "words"),
    ("A-1051", "late", "1 of 4 done.", "says it is late"),
    ("A-1029", "on_time", "Nearly there.", "does not say so"),
])
def test_wrong_replies_are_caught(id, status, reply, part):
    assert part in " ".join(check(status, reply, facts(id)))


@pytest.mark.parametrize("id,status,reply", [
    ("A-1042", "on_time", "You are at 2 of 3 clears. The last one should be done by Mon 21 Dec 21:30 UTC."),
    ("A-1042", "on_time", "2 of 3 clears are done and your order is not finished yet. 1 left."),
    ("A-1038", "late", "2 of 3 are done. It will not be on time, sorry: the next loot clear opens after Tuesday's reset."),
    ("A-1029", "done", "Yes, your order is done."),
])
def test_right_replies_pass(id, status, reply):
    assert check(status, reply, facts(id)) == []


