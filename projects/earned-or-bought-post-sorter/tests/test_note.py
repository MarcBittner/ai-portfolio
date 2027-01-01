import pytest
from test_sort import OAT

from postsort import note
from postsort.load import load_brand
from postsort.sort import CHOICES, sort_week

BRAND = load_brand(OAT)


def built(choice="earned"):
    return note.build(sort_week(BRAND, choice), choice)


def reasons(choice):
    return {s["id"]: s["struck"] for s in built(choice)}


def check(text, choice="earned"):
    return note.check(text, {p["id"]: p for p in sort_week(BRAND, choice)})


@pytest.mark.parametrize("choice", CHOICES)
def test_each_draft_has_exactly_one_struck_sentence_and_its_correction_passes(choice):
    sentences = built(choice)
    assert len(sentences) <= 5
    struck = [s for s in sentences if s["struck"]]
    assert len(struck) == 1
    assert check(struck[0]["fix_template"], choice) is None


def test_praise_for_the_bought_post_is_struck_although_its_number_is_right():
    s = next(s for s in built() if s["struck"])
    assert "1,294,650" in s["text"] and "not in the group" in s["struck"]


@pytest.mark.parametrize("text,word", [
    ("{w01.title} went viral.", "not in the group"),
    ("New flavour drop: maple oat bites was our best post.", "not in the group"),
    ("A hit all round.", "names no post"),
    ("{w11.title} had {w11.shown} views.", "ads are in it"),
    ("{w11.title} had 9,000 views without an ad.", "typed"),
    ("{w11.title} did well because people love farmers.", "reason"),
    ("{w99.title} was fine.", "no such"),
])
def test_check_reads_meaning_as_well_as_digits(text, word):
    assert word in check(text)


def test_saying_a_post_was_not_a_hit_is_allowed():
    assert check("{w01.title} was not a real hit.") is None


def test_release_is_closed_while_a_struck_sentence_stands_and_takes_a_name():
    with pytest.raises(note.Closed, match="struck"):
        note.release(built(), "Tester", [])
    struck = next(s["id"] for s in built() if s["struck"])
    text = note.release(built(), "Tester", [struck])
    assert "Released by Tester" in text and "Fans loved" not in text
    for name in ("", "   ", "x" * 61):
        with pytest.raises(note.Closed, match="name"):
            note.release(built(), name, [struck])
