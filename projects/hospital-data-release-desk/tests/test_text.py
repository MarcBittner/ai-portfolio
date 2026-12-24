from datetime import date

import pytest

from releasedesk import deid

ANNA = deid.Person("40010001", "Anna", "Whitlock", date(1960, 5, 1))
BORIS = deid.Person("40010002", "Boris", "Tenning", date(1960, 5, 1))
ROSTER = deid.Roster([ANNA, BORIS])


def clean(text, mode="shifted", **kw):
    return deid.redact(text, ANNA, ROSTER, deid.DateRule(mode, shift=10, anchor=date(2025, 3, 1), **kw))


def test_removes_the_patient_the_record_number_and_contact_details():
    out = clean("Whitlock, Anna (MRN: 40010001) call 312-555-0142 or anna@example.org. SSN 123-45-6789.")
    for secret in ("Whitlock", "Anna", "40010001", "0142", "example", "6789"):
        assert secret not in out


def test_removes_another_patient_and_a_relative_but_keeps_the_medicine():
    out = clean("Wife Maria present. Results mixed up with Boris Tenning. Saw Boris Tenning. ECOG 1, stage IIIA.")
    assert "Maria" not in out and "Boris" not in out and "Tenning" not in out
    assert "ECOG 1, stage IIIA" in out


@pytest.mark.parametrize("written", ["2025-03-13", "03/13/2025", "3/13/25", "March 13, 2025", "13 Mar 2025"])
def test_dates_in_text_follow_the_rule_of_the_table_dates(written):
    assert clean(f"Seen {written}.") == "Seen 2025-03-23."
    assert clean(f"Seen {written}.", "year") == "Seen 2025."
    assert clean(f"Seen {written}.", "offset") == "Seen [day 12]."


def test_ages_over_89_only_go_when_the_data_must_be_deidentified():
    assert "94" in clean("A 94-year-old woman.")
    assert "94" not in clean("A 94-year-old woman.", "year")


@pytest.mark.parametrize("text, why", [
    ("Wh1tlock seen again.", "surname"),
    ("Whitlok seen again.", "surname"),
    ("Chart 4001 0001 scanned.", "record number"),
    ("Chart 4OO1OOO1 scanned.", "record number"),
    ("Seen on the 3rd of March.", "date"),
])
def test_second_look_finds_what_exact_removal_cannot(text, why):
    out = clean(text)
    hits = deid.second_look(out, ANNA, ROSTER, "shifted")
    assert [why in h.why for h in hits] == [True]
    masked = deid.mask(out, hits)
    assert deid.second_look(masked, ANNA, ROSTER, "shifted") == []


def test_second_look_is_quiet_on_clean_clinical_text():
    text = clean("Anna Whitlock, ECOG 1, BP 120/80, pain 3/10, white lock of hair. Hgb 11.2. 2025-03-13 CT chest 5 mm.")
    assert deid.second_look(text, ANNA, ROSTER, "shifted") == []


@pytest.mark.parametrize("text, score", [
    ("ECOG 1", 1), ("ECOG PS: 0", 0), ("ECOG performance status of 2", 2), ("ECOG was 1, now 2", 2),
    ("ECOG 1-2", None), ("ECOG 1. Later ECOG 2.", None),
])
def test_ecog_is_read_or_left_open(text, score):
    assert deid.read_ecog(text) == (True, score)


def test_no_ecog_in_the_note():
    assert deid.read_ecog("Feeling better.") == (False, None)
