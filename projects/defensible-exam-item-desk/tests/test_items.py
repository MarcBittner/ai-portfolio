import re

import pytest

from itemdesk import items
from itemdesk.items import InputError, check, enemies, parse, repair, terms_of
from itemdesk.main import SAMPLE, SETS


def batch(name="green-belt"):
    return {i.id: i for i in parse((SAMPLE / SETS[name]["file"]).read_text())}, terms_of(SETS[name]["terms"])


def codes(item, terms=()):
    return [f.code for f in check(item, terms).findings if f.fix != "note"]


def test_the_planted_faults_and_only_those_are_found():
    b, terms = batch()
    assert {k: codes(i, terms) for k, i in b.items() if codes(i, terms)} == {
        "GB-02": ["negative"], "GB-05": ["two"], "GB-06": ["key"], "GB-07": ["two"], "GB-08": ["longest"], "GB-11": ["key"], "GB-13": ["echo"],
        "GB-15": ["term"], "GB-18": ["two"], "GB-19": ["above"], "GB-22": ["level"], "GB-23": ["none"]}
    b, terms = batch("devops")
    assert {k: codes(i, terms) for k, i in b.items() if codes(i, terms)} == {
        "DO-01": ["two"], "DO-03": ["two"], "DO-05": ["term"], "DO-06": ["absolute"]}


def test_two_defensible_answers_are_named_with_their_reading():
    b, terms = batch()
    text = check(b["GB-05"], terms).findings[0].text
    assert "B and C can both be defended" in text and "B is right for: without a shift" in text


def test_a_wrong_key_says_which_mistake_the_writer_made():
    b, _ = batch()
    assert check(b["GB-11"]).findings[0].text == "The key is C, but the numbers in the stem give D, 62. Mistake: rounds down, which misses the margin."


@pytest.mark.parametrize("name", ["green-belt", "devops"])
def test_each_repair_the_rules_make_passes_the_same_check(name):
    b, terms = batch(name)
    for i in b.values():
        r = check(i, terms)
        if r.state in ("edit", "rekey"):
            new, did = repair(i, terms)
            assert did and check(new, terms).state in ("clean", "confirm"), i.id


def test_a_repair_keeps_the_meaning_of_the_key():
    b, terms = batch()
    assert repair(b["GB-07"], terms)[0].stem.endswith("Give the final yield, after rework.")
    assert repair(b["GB-05"], terms)[0].key == "C"
    assert repair(b["GB-06"], terms)[0].key == "C"


def test_what_needs_a_writer_is_left_alone_and_briefed():
    b, terms = batch()
    new, did = repair(b["GB-19"], terms)
    assert new == b["GB-19"] and did == []
    assert "Replace the 'of the above' option" in items.brief(check(b["GB-19"], terms))


def test_no_right_option_and_a_twin():
    text = ("Item: X\nDomain: D\nLevel: Apply\nStem: Severity 2, occurrence 3 and detection 5. What is the RPN?\n"
            "A) 30\nB) 30.0\nC) 10\nD) 6\nKey: A")
    i = parse(text)[0]
    assert codes(i) == ["two"] and "Both print the same value" in check(i).findings[0].text
    new, _ = repair(i)
    assert check(new).state == "clean" and new.options[0] == "30"


def test_at_least_is_no_negative():
    b, _ = batch()
    i = b["GB-01"]
    assert codes(items.replace(i, stem="Which chart needs at least 20 points?")) == []
    assert codes(items.replace(i, stem="Which chart is least useful here?")) == ["negative"]


def test_an_item_that_answers_another_is_found():
    b, _ = batch()
    assert [(p["a"], p["b"]) for p in enemies(list(b.values()))] == [("GB-20", "GB-21")]
    twin = items.replace(b["GB-14"], id="GB-99", stem=b["GB-14"].stem.replace("failure mode", "risk"))
    assert ("GB-14", "GB-99") in [(p["a"], p["b"]) for p in enemies([b["GB-14"], twin])]


def test_text_survives_the_round_trip():
    b, _ = batch()
    for i in b.values():
        assert parse(i.text()) == [i]


@pytest.mark.parametrize(("text", "why"), [
    ("", "no item"), ("hello", "Line 1: cannot read"), ("Stem: x", "starts with 'Item"), ("Item: 1\nStem: x", "missing"),
    ("Item: 1\nStem: x\nStem: y", "Line 3: Stem appears twice"),
    ("Item: 1\nDomain: d\nLevel: Guess\nStem: x\nA) 1\nB) 2\nC) 3\nD) 4\nKey: A", "level 'Guess'"),
    ("Item: 1\nDomain: d\nLevel: Apply\nStem: x\nA) 1\nB) 2\nC) 3\nD) 4\nKey: E", "key must be"),
])
def test_text_that_cannot_be_read_says_where(text, why):
    with pytest.raises(InputError, match=re.escape(why)):
        parse(text)


def test_a_house_term_needs_both_words():
    with pytest.raises(InputError, match="line 2"):
        terms_of("a, not b\nonly one")
