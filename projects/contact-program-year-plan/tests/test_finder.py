import builtins
from pathlib import Path

import pandas as pd
import pytest

from yearplan import finder, records

DATA = Path(__file__).resolve().parents[1] / "data"
A = "Admissions contacts program"
F = "Fundraising contacts program"


@pytest.fixture(scope="module")
def college():
    return records.load(DATA / "college")


@pytest.fixture(scope="module")
def found(college):
    return finder.find(college)


def names(items):
    return {w["work"] for w in items}


def one(found, name):
    return next(w for w in found["work"] if w["work"] == name)


def test_the_june_work_is_found_in_january(found):
    piece = one(found, "Summer music week registration")
    assert piece["department"] == "Events"
    assert piece["months"] == [5, 6]
    assert "May and June" in piece["evidence"]


def test_with_six_months_of_records_it_is_not(college):
    short = names(finder.find(records.last_months(college, "2026-07"))["work"])
    assert "Applicant records" in short
    assert "Summer music week registration" not in short


def test_the_machine_account_makes_no_work_and_its_file_is_asked_about(found):
    assert "svc-nightly" in found["machines"]
    assert "Nightly contact copy" not in names(found["work"])
    assert any(q["work"] == "Nightly contact copy" for q in found["questions"])


def test_a_password_change_is_no_work(found):
    assert found["work"]
    assert "password change" not in names(found["work"]) | names(found["questions"])


def test_the_renamed_department_counts_as_one(found):
    assert found["renamed"] == {"Communications": "Marketing"}
    assert one(found, "Newsletter sending")["department"] == "Marketing"


def test_a_person_in_two_departments_counts_once(found):
    assert found["people"][A].count("evt-02") == 1


def test_a_file_sent_in_the_providers_name_belongs_to_the_department_that_does_the_work(found):
    piece = one(found, "Gift receipts")
    assert piece["department"] == "Fundraising"
    assert "Accounts program each January" in piece["evidence"]


def test_work_that_ended_two_years_ago_moves_nowhere(found):
    assert "Phone appeal list" in names(found["ended"])
    assert "Phone appeal list" not in names(found["work"])


def test_the_cancelled_year_does_not_hide_the_year_before(found):
    assert one(found, "Alumni weekend sign-up")["months"] == [10]


def test_what_cannot_be_decided_is_a_question(found):
    assert found["questions"]
    assert all(q["ask"].startswith(("head of", "the registrar", "finance chief")) for q in found["questions"])


def test_the_finder_never_opens_a_true_list(college, monkeypatch):
    opened = []
    real_open, real_read = builtins.open, pd.read_csv

    def spy_open(path, *args, **kwargs):
        opened.append(str(path))
        return real_open(path, *args, **kwargs)

    def spy_read(path, *args, **kwargs):
        opened.append(str(path))
        return real_read(path, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", spy_open)
    monkeypatch.setattr(pd, "read_csv", spy_read)
    result = finder.find(records.load(DATA / "practice" / "01"))
    assert result["work"]
    assert opened and not [p for p in opened if "truth" in p]
    assert F in {w["program"] for w in result["work"]}
