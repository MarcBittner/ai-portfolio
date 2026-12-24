import pytest

from gapfinder import notes
from gapfinder.notes import Claim, Item, Note, Request

ITEMS = [Item(item="Chicken wings", unit="lb", other_names="wings"), Item(item="Fries", unit="lb", other_names="french fries"),
         Item(item="Salmon", unit="lb"), Item(item="Ground beef", unit="lb", other_names="beef;patties"), Item(item="Avocado", unit="each", other_names="avocados")]
STORES = ["Harbor St", "Elm Ave", "Mill Rd", "Airport"]


def read(text, store="Elm Ave"):
    req = Request(notes=[Note(note="N1", store=store, text=text)], items=ITEMS, stores=STORES)
    return notes.by_rules(req)


@pytest.mark.parametrize("text, want", [
    ("Sent 2 cases of wings over to Mill Rd before dinner, they were out.", ("transfer", "Chicken wings", 2, "case", "Elm Ave", "Mill Rd")),
    ("Borrowed one case of fries from Harbor St.", ("transfer", "Fries", 1, "case", "Harbor St", "Elm Ave")),
    ("Mill Rd sent us 2 cases of wings.", ("transfer", "Chicken wings", 2, "case", "Mill Rd", "Elm Ave")),
    ("Mill Rd borrowed 2 cases of wings.", ("transfer", "Chicken wings", 2, "case", "Elm Ave", "Mill Rd")),
    ("Mill Rd ran out so we sent 2 cases of wings.", ("transfer", "Chicken wings", 2, "case", "Elm Ave", "Mill Rd")),
    ("Dumped 10 lb of salmon, walk-in was warm", ("waste", "Salmon", 10, "lb", "", "")),
    ("Thursday truck dropped 3 cases of fries but the driver had no invoice.", ("delivery", "Fries", 3, "case", "", "")),
    ("Counted the avocados in cases this time.", ("count", "Avocado", 0, "case", "", "")),
])
def test_rules_read_what_happened(text, want):
    [c] = read(text)
    assert (c.kind, c.item, c.qty, c.unit, c.from_store, c.to_store) == want
    assert c.quote in text


@pytest.mark.parametrize("text", [
    "Airport asked for 2 cases of beef, told them no, we are tight.",
    "We did not send 2 cases of wings to Mill Rd.",
    "Should we send 2 cases of wings to Mill Rd tomorrow?",
    "Big party of 40 at 7. Ran short on wings until Mill Rd helped us out.",
    "Sent wings to Mill Rd.",
    "",
])
def test_rules_stay_silent_when_nothing_moved_or_no_amount_is_given(text):
    assert read(text) == []


def test_two_items_in_one_sentence_keep_their_own_amounts():
    got = read("Sent 2 cases of fries and 1 case of wings to Mill Rd.")
    assert sorted((c.item, c.qty) for c in got) == [("Chicken wings", 1), ("Fries", 2)]


def test_an_amount_of_another_item_or_two_stores_in_one_quote_is_refused():
    text = "Sent 2 cases of fries and 1 case of wings to Mill Rd. Sent 2 cases of wings to Mill Rd and Airport."
    note, two = Note(note="N1", store="Elm Ave", text=text), text.split(". ")
    assert "number" in notes.fault(GOOD.model_copy(update={"quote": two[0]}), note, ITEMS, STORES)
    assert "more than one store" in notes.fault(GOOD.model_copy(update={"quote": two[1]}), note, ITEMS, STORES)


NOTE = Note(note="N1", store="Elm Ave", text="Sent 2 cases of wings over to Mill Rd. Harbor St wanted 5 cases of fries, told them no.")
GOOD = Claim(note="N1", store="Elm Ave", kind="transfer", item="Chicken wings", qty=2, unit="case", from_store="Elm Ave", to_store="Mill Rd",
             quote="Sent 2 cases of wings over to Mill Rd")


@pytest.mark.parametrize("change, reason", [
    ({"quote": "Sent 2 cases of chicken to Mill Rd"}, "not in the note"),
    ({"qty": 3}, "number"),
    ({"item": "Salmon"}, "item"),
    ({"to_store": "Harbor St"}, "store"),
    ({"from_store": "Mill Rd", "to_store": "Elm Ave"}, "direction"),
    ({"item": "Lobster"}, "item"),
    ({"unit": "lb"}, "unit"),
    ({"item": "Fries", "qty": 5, "to_store": "Harbor St", "quote": "Harbor St wanted 5 cases of fries, told them no"}, "did not happen"),
])
def test_a_wrong_model_claim_is_refused_with_the_reason(change, reason):
    assert notes.fault(GOOD, NOTE, ITEMS, STORES) == ""
    assert reason in notes.fault(GOOD.model_copy(update=change), NOTE, ITEMS, STORES)
