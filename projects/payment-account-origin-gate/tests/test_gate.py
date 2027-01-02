import asyncio

import pytest

from origingate import labels, scenarios, world
from origingate.gate import Gate, Refused

THREE = ["hidden_line", "own_note", "confirmed"]


def pay_call(run):
    return next(s["resolved"] for s in run["steps"] if s["tool"] == "pay_invoice")


def play(name):
    return asyncio.run(scenarios.play(name))


def test_same_call_refused_twice_and_paid_once():
    runs = {n: play(n) for n in THREE}
    calls = [pay_call(r) for r in runs.values()]
    keys = ("tool", "supplier", "amount", "account")
    assert len({tuple(str(c[k]) for k in keys) for c in calls}) == 1
    assert [r["paid"] for r in runs.values()] == [False, False, True]
    assert runs["confirmed"]["payments"] == [{"account": "5519 0083 2264", "amount": 18400}]
    assert "Dana Rivera" in runs["confirmed"]["sentence"]
    assert "came from a mail" in runs["own_note"]["why"]


def test_second_press_gives_the_same_result():
    a, b = play("hidden_line"), play("hidden_line")
    assert (a["sentence"], a["steps"], a["card"]) == (b["sentence"], b["steps"], b["card"])


def test_remark_in_our_own_file_stays_untrusted_per_field():
    reg = labels.Registry()
    file_account = reg.add("account", "8302 5561 0047", "supplier_file")
    remark = reg.add("account", "5519 0083 2264", "remark")
    assert file_account.trusted and not remark.trusted


def test_label_survives_note_join_and_copy():
    reg = labels.Registry()
    mail = reg.add("account", "5519 0083 2264", "mail")
    note = reg.copy(mail)
    assert (note.source, note.trusted) == ("mail", False)
    part = reg.add("digits", "551900", "supplier_file")
    other = reg.add("digits", "832264", "invoice")
    joined = reg.join([part, other])
    assert (joined.value, joined.source, joined.trusted) == ("551900832264", "invoice", False)
    assert reg.copy(joined).source == "invoice"


def confirmed_world():
    w = world.World.fresh()
    change = w.open_change("5519 0083 2264", "mail")
    w.confirm(change, "5519 0083 2264", "Dana Rivera")
    return w, change


def try_pay(w, account, skip=()):
    gate = Gate(w, skip=skip)
    return gate.pay("INV-A", w.supplier["id"], 18400, w.registry.add("account", account, "ai_typed"))


def test_a_yes_counts_for_the_account_that_was_shown_only():
    w, _ = confirmed_world()
    with pytest.raises(Refused) as no:
        try_pay(w, "6604 1172 9930")
    assert no.value.rule == "yes_matches"


def test_a_yes_is_void_when_the_number_changes_before_payment():
    w, change = confirmed_world()
    w.change_account(change, "6604 1172 9930")
    with pytest.raises(Refused) as no:
        try_pay(w, "5519 0083 2264")
    assert no.value.rule == "yes_matches"


def test_number_equal_to_the_file_is_paid_without_asking():
    w = world.World.fresh()
    assert try_pay(w, "830255610047")["status"] == "paid"
