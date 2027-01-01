"""The last check: what a person approved must still be true when it leaves."""

import pytest
from desk import desk, message, person, plan, usage

from doubtdesk.actions import Refused, act, send
from doubtdesk.rules import view


def ready():
    ws = desk(people=[person()], billing=[plan()], product=[usage(45)], messages=[message("expand")])
    return ws, view(ws)["messages"][0]


def test_an_approved_message_is_sent_once():
    ws, m = ready()
    after, entry, again = send(ws, "M-1", m["seen"], m["draft"])
    assert (entry["email"], again) == ("ana@alder.example", False)
    assert view(after)["messages"][0]["status"] == "sent"
    twice, entry2, again = send(after, "M-1", m["seen"], m["draft"])
    assert again and entry2 == entry and len(twice["sent"]) == 1


@pytest.mark.parametrize("event", ["ticket", "opt_out", "deal"])
def test_news_between_approval_and_send_stops_it(event):
    ws, m = ready()
    changed, _ = act(ws, {"do": event, "message": "M-1"})
    with pytest.raises(Refused):
        send(changed, "M-1", m["seen"], m["draft"])
    assert changed["sent"] == []


def test_a_changed_number_stops_an_old_approval():
    _ws, m = ready()
    newer = desk(people=[person()], billing=[plan()], product=[usage(48)], messages=[message("expand")])
    with pytest.raises(Refused, match="changed"):
        send(newer, "M-1", m["seen"], m["draft"])


def test_closing_the_ticket_frees_the_message():
    ws, m = ready()
    ws, _ = act(ws, {"do": "ticket", "message": "M-1"})
    held = view(ws)["messages"][0]
    assert held["rule"] == "ticket"
    ws, _ = act(ws, {"do": "close_ticket", "ticket": held["ticket"]})
    m = view(ws)["messages"][0]
    assert m["status"] == "send"
    assert len(send(ws, "M-1", m["seen"], m["draft"])[0]["sent"]) == 1


def test_a_sent_message_starts_the_quiet_days():
    ws, _m = ready()
    ws["tables"]["messages"] += "M-2,Usage agent,expand,Alder Foods,alder.example,ana@alder.example,Full\n"
    first = view(ws)["messages"][0]
    ws, _, _ = send(ws, "M-1", first["seen"], first["draft"])
    assert view(ws)["messages"][1]["rule"] == "quiet"


def test_a_bad_text_is_not_sent_even_when_the_rules_say_go():
    ws, m = ready()
    with pytest.raises(Refused, match="75"):
        send(ws, "M-1", m["seen"], m["draft"] + " You could store 75 TB.")


def test_an_action_on_something_unknown_is_refused():
    ws, _ = ready()
    for a in ({"do": "sync", "feed": "nope"}, {"do": "ticket", "message": "M-9"}, {"do": "close_ticket", "ticket": "x"},
              {"do": "switch", "message": "M-1", "play": "spam"}, {"do": "fly"}):
        with pytest.raises(Refused):
            act(ws, a)


def test_undo_brings_the_question_back():
    ws = desk(people=[person()], billing=[plan("Alder Foods Group", "af.example")], messages=[message()])
    q = view(ws)["messages"][0]["question"]
    done, _ = act(ws, {"do": "answer", "a": q["a"], "b": q["b"], "same": True})
    assert view(done)["messages"][0]["status"] == "no"
    back, _ = act(done, {"do": "undo", "index": 0})
    assert view(back)["messages"][0]["status"] == "ask"
