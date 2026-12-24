from datetime import date

import pytest

from promiseplanner import reader

FROM = date(2027, 1, 4)
PIECES = [
    {"id": "history", "name": "Shipment history screen", "words": ["shipment history"]},
    {"id": "signon", "name": "Single sign-on", "words": ["single sign-on", "SSO"]},
    {"id": "export", "name": "Nightly export", "words": ["export", "warehouse"]},
    {"id": "audit", "name": "Record of who changed what", "words": ["who changed what", "audit trail"]},
    {"id": "alerts", "name": "Alert when a file is late", "words": ["alerts"]},
]
NOTE = """Great call with Bramble Pharma this morning. They want in: $180k a year, not signed yet but as good as.
I told them we go live by 27 January. They need to see the shipment history, single sign-on, and a nightly export.
Their security team also asked who changed what in the records. They don't need alerts."""


def rules(note, customers=()):
    return reader.by_rules(note, PIECES, FROM, list(customers))


def ids(found):
    return [n["piece"] for n in found["needs"]]


def test_rules_read_the_sample_note():
    got = rules(NOTE)
    assert got["customer"]["value"] == "Bramble Pharma"
    assert got["date"]["value"] == "2027-01-27"
    assert got["worth"]["value"] == 180000
    assert got["signed"]["value"] is False
    assert ids(got) == ["history", "signon", "export", "audit"]
    for part in [got["customer"], got["date"], got["worth"], got["signed"], *got["needs"]]:
        assert part["quote"] in NOTE


@pytest.mark.parametrize(("text", "want"), [
    ("live by January 27th", "2027-01-27"),
    ("live by 27 Jan 2027", "2027-01-27"),
    ("live by 2027-02-12", "2027-02-12"),
    ("live by the end of February", "2027-02-28"),
    ("live in three weeks", "2027-01-25"),
    ("live in 6 weeks", "2027-02-15"),
    ("live by 3 December", "2027-12-03"),
    ("live by 31 February", None),
    ("live soon", None),
    ("we may 5 times ask", None),
    ("live by 1/27", "2027-01-27"),
    ("live by 2/12/2027", "2027-02-12"),
    ("support is on 24/7", None),
    ("half of it, 1/2, is done", None),
])
def test_dates(text, want):
    assert (rules(text)["date"] or {}).get("value") == want


def test_the_date_of_the_promise_wins_over_other_dates():
    assert rules("We met on 5 January. They go live by 12 February.")["date"]["value"] == "2027-02-12"


@pytest.mark.parametrize(("text", "want"), [
    ("$180,000 a year", 180000), ("$1.2M a year", 1200000), ("worth 60k", 60000), ("$5k a month", 60000),
    ("$90000", 90000), ("in 6 weeks", None),
])
def test_worth(text, want):
    assert (rules(text)["worth"] or {}).get("value") == want


@pytest.mark.parametrize(("text", "want"), [
    ("They signed yesterday.", True), ("The contract is signed.", True), ("not signed yet", False),
    ("They haven't signed.", False), ("Once signed we start.", False), ("They will sign next week.", False), ("Nice call.", False),
    ("They need single sign-on.", False), ("They signed the NDA.", False), ("They signed a letter of intent.", False),
    ("They signed the NDA. The contract is signed too.", True),
])
def test_signed(text, want):
    assert rules(text)["signed"]["value"] is want


def test_a_need_that_is_refused_is_not_a_need():
    assert ids(rules("They don't need alerts but want SSO.")) == ["signon"]
    assert ids(rules("They need an export, no SSO.")) == ["export"]
    assert ids(rules("They need SSO. Alerts are not needed.")) == ["signon"]
    # Words inside other words do not count.
    assert ids(rules("They are exporters of lessons.")) == []


def test_known_customers_are_recognised_anywhere():
    assert rules("spoke again, tern grocers want the export", ["Tern Grocers"])["customer"]["value"] == "Tern Grocers"


def test_a_customer_named_after_promised():
    assert rules("I promised Zeta Labs an export.")["customer"]["value"] == "Zeta Labs"


def model_says(**changes):
    said = {
        "customer": "Bramble Pharma", "date": "2027-01-27", "date_quote": "go live by 27 January",
        "worth": 180000, "worth_quote": "$180k a year", "signed": False,
        "needs": [{"piece": "history", "quote": "shipment history"}, {"piece": "audit", "quote": "who changed what"}],
    }
    return {**said, **changes}


def read(said, note=NOTE):
    return reader.checked(said, note, PIECES, FROM, [])


def test_a_model_answer_that_matches_the_note_is_used():
    got = read(model_says())
    assert ids(got) == ["history", "audit"] and got["refused"] == []
    # The word list found two more. They are offered, not added.
    assert [m["piece"] for m in got["maybe"]] == ["signon", "export"]


def test_what_the_model_makes_up_is_refused():
    got = read(model_says(
        customer="Globex", date="2027-01-20", worth=250000, signed=True,
        needs=[{"piece": "export", "quote": "daily export to a warehouse"}, {"piece": "billing", "quote": "$180k a year"},
               {"piece": "alerts", "quote": "They don't need alerts"}, {"piece": "history", "quote": "shipment history"}]))
    # Where the model is refused, the rules answer instead.
    assert got["customer"]["value"] == "Bramble Pharma"
    assert got["date"]["value"] == "2027-01-27"
    assert got["worth"]["value"] == 180000
    assert got["signed"]["value"] is False
    assert ids(got) == ["history"]
    assert len(got["refused"]) == 7


def test_odd_model_shapes_do_not_break_the_reader():
    for said in ({}, {"needs": "all"}, {"needs": [None, 3, {}]}, {"date": 5, "customer": ["x"], "worth": "lots"}):
        assert ids(read(said)) == []
