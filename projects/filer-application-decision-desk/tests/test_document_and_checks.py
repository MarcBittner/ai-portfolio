from datetime import date

import pytest

from filerdesk import checks, document, samples

FORM = {"entity": "Harbor Point LLC", "signer": "Dana Whitfield", "tax_number": "84-2917365"}
TEXT = samples.statement(
    "Harbor Point LLC", "Dana Whitfield", "Managing Member", "84-2917365", date(2026, 11, 18), date(2029, 3, 3)
)


def results(text=TEXT, form=FORM, submitted="2026-12-01", already=None):
    reading = document.read(text)
    for name, fact in reading.items():
        fact["label"] = document.LABELS[name]
    return {c["key"]: c for c in checks.run(form, reading, submitted, already)}


def test_reads_each_fact_with_its_line():
    found = document.read(TEXT)
    assert {k: (v["value"], v["line"]) for k, v in found.items()} == {
        "signer": ("Dana Whitfield", 3),
        "title": ("Managing Member", 3),
        "entity": ("Harbor Point LLC", 3),
        "tax_number": ("84-2917365", 5),
        "signature": ("Dana Whitfield", 7),
        "signed_on": ("2026-11-18", 8),
        "sworn_on": ("2026-11-18", 11),
        "commission_expires": ("2029-03-03", 12),
    }


def test_a_fact_stated_twice_is_a_problem_not_a_guess():
    fact = document.read(TEXT + "\nDate signed: December 1, 2026\n")["signed_on"]
    assert fact["value"] is None
    assert fact["problem"] == "stated twice: 2026-11-18 on line 8 and 2026-12-01 on line 14"
    assert document.read(TEXT + "\nDate signed: 2026-11-18\n")["signed_on"]["value"] == "2026-11-18"


def test_an_impossible_date_is_said_to_be_one():
    fact = document.read(TEXT.replace("Date signed: November 18", "Date signed: November 31"))["signed_on"]
    assert fact["problem"] == "November 31, 2026 is not a real date"


def test_everything_passes_on_the_sample():
    assert {c["result"] for c in results().values()} == {"PASS"}


@pytest.mark.parametrize(
    ("key", "old", "new", "submitted", "want"),
    [
        ("entity", "Harbor Point LLC", "Harbor Point", None, "REVIEW"),
        ("entity", "Harbor Point LLC", "HARBOR POINT, L.L.C.", None, "PASS"),
        ("entity", "Harbor Point LLC", "Harbour Point LLC", None, "FAIL"),
        ("signer", "Signed: Dana", "Signed: Robin", None, "FAIL"),
        ("title", "Managing Member", "Office Manager", None, "REVIEW"),
        ("tax_number", "84-2917365", "842917366", None, "FAIL"),
        ("tax_number", "84-2917365", "842917365", None, "PASS"),
        # November 18, 2026 and 90 days is February 16, 2027
        ("fresh", "", "", "2027-02-16", "PASS"),
        ("fresh", "", "", "2027-02-17", "FAIL"),
        ("fresh", "", "", "2026-11-17", "FAIL"),
        ("sworn", "before me on November 18", "before me on November 17", None, "FAIL"),
        ("sworn", "before me on November 18", "before me on November 19", None, "REVIEW"),
        ("commission", "March 3, 2029", "November 18, 2026", None, "PASS"),
        ("commission", "March 3, 2029", "November 17, 2026", None, "FAIL"),
        ("commission", "Notary public, commission expires: March 3, 2029", "", None, "FAIL"),
    ],
)
def test_each_rule_at_its_edge(key, old, new, submitted, want):
    c = results(TEXT.replace(old, new) if old else TEXT, submitted=submitted or "2026-12-01")[key]
    assert c["result"] == want, c["detail"]


def test_a_second_application_of_a_filer_with_access_fails():
    assert results(already="FA-1006")["once"]["detail"] == "FA-1006 already gave access under 84-2917365."


@pytest.mark.parametrize("text", ["", "\x00\ufffd" * 50, "I, " * 6000, "of " * 6000, "A" * 20000, "I, A B, am " + "a " * 9000])
def test_nonsense_fails_the_checks_quickly(text):
    assert {c["result"] for c in results(text).values()} == {"FAIL"}


@pytest.mark.parametrize("name", ["Maria de la Cruz", "Élodie Moreau", "noor aziz", "Sam Ortiz, Jr."])
def test_names_are_read_as_people_write_them(name):
    text = TEXT.replace("Dana Whitfield", name).replace("Managing Member", "managing member")
    found = results(text, {**FORM, "signer": name})
    assert {c["result"] for c in found.values()} == {"PASS"}, found


@pytest.mark.parametrize(
    ("submitted", "said"),
    [("2026-11-18", "Signed on the day it was submitted."), ("2026-11-19", "Signed 1 day before it was submitted.")],
)
def test_days_are_counted_in_plain_words(submitted, said):
    assert results(submitted=submitted)["fresh"]["detail"] == said
