"""Which wording governs a date of service. Every expected value was read off the documents by hand."""
import pytest

from wordinggate.documents import BadDocument, parse, sample_documents
from wordinggate.golden import GOLDEN, LF
from wordinggate.wording import governing, history

DOCS = sample_documents()
PT = "3.1"
TELE = "2.1/telehealth visit"
INSULIN = "2.1/insulin, 30-day supply"


def doc(name, kind, adopted, effective, body, options="PPO, HDHP"):
    return parse(f"Document: {name}\nGroup: G\nKind: {kind}\nOptions: {options}\nAdopted: {adopted}\n"
                 f"Effective: {effective}\n\n{body}\n")


def visits(name, kind, adopted, effective, n, **k):
    return doc(name, kind, adopted, effective, f"## 3.1 Therapy\nThe plan covers {n} visits.", **k)


BASE = visits("Base", "plan document", "2025-11-01", "2026-01-01", 40)


@pytest.mark.parametrize("date,expected", [
    ("2025-12-31", "Larkspur Foods plan document 2025"),
    ("2026-01-01", "Larkspur Foods plan document 2026"),
    ("2026-03-31", "Larkspur Foods plan document 2026"),
    ("2026-04-01", "Larkspur Foods Amendment 1"),
])
def test_wording_changes_on_the_effective_day_itself(date, expected):
    assert governing(DOCS, LF, "PPO", date, PT).unit.doc.name == expected


def test_one_table_row_is_replaced_and_its_neighbours_stay():
    assert governing(DOCS, LF, "PPO", "2026-08-03", TELE).unit.cells["PPO"] == "$20 copay"
    er = governing(DOCS, LF, "PPO", "2026-08-03", "2.1/emergency room visit").unit
    assert er.doc.name == "Larkspur Foods plan document 2026"


def test_amendment_for_one_option_leaves_the_other_option_alone():
    assert governing(DOCS, LF, "HDHP", "2026-09-01", INSULIN).unit.doc.name == "Larkspur Foods Amendment 3"
    assert governing(DOCS, LF, "PPO", "2026-09-01", INSULIN).unit.doc.name == "Larkspur Foods plan document 2026"


def test_adopted_but_not_yet_in_force_does_not_count():
    g = governing(DOCS, LF, "PPO", "2026-12-31", "2.1/specialist visit")
    assert g.unit.cells["PPO"] == "$45 copay"
    assert governing(DOCS, LF, "PPO", "2027-01-01", "2.1/specialist visit").unit.cells["PPO"] == "$55 copay"


def test_restated_plan_document_ends_earlier_amendments():
    amendment = visits("Am", "amendment", "2026-03-01", "2026-04-01", 20)
    restated = visits("New base", "plan document", "2026-11-01", "2027-01-01", 30)
    docs = [BASE, amendment, restated]
    assert "20 visits" in governing(docs, "G", "PPO", "2026-12-31", PT).unit.text
    assert "30 visits" in governing(docs, "G", "PPO", "2027-01-01", PT).unit.text


def test_section_dropped_by_the_restated_document_is_gone():
    restated = doc("New base", "plan document", "2026-11-01", "2027-01-01", "## 9.9 Other\nText.")
    assert governing([BASE, restated], "G", "PPO", "2027-02-01", PT).unit is None


def test_deleted_section_has_no_wording():
    gone = doc("Am", "amendment", "2026-03-01", "2026-04-01", "## 3.1 Therapy\nDeleted.")
    g = governing([BASE, gone], "G", "PPO", "2026-05-01", PT)
    assert g.unit is None and "deleted" in g.problem.lower()


def test_deleting_a_table_section_ends_its_rows():
    base = doc("Base", "plan document", "2025-11-01", "2026-01-01", "## 2.1 S\n| Service | PPO | HDHP |\n| MRI | $1 | $2 |")
    gone = doc("Am", "amendment", "2026-03-01", "2026-04-01", "## 2.1 S\nDeleted.")
    g = governing([base, gone], "G", "PPO", "2026-05-01", "2.1/mri")
    assert g.unit is None and "deleted" in g.problem
    assert [h["state"] for h in history([base, gone], "G", "PPO", "2026-05-01", "2.1/mri")] == ["replaced", "in force"]
    assert governing([base, gone], "G", "PPO", "2026-03-31", "2.1/mri").unit.cells["PPO"] == "$1"


def test_signing_order_against_starting_order_is_a_conflict():
    early_start = visits("Signed last", "amendment", "2026-08-14", "2026-07-01", 20)
    late_start = visits("Signed first", "amendment", "2026-06-20", "2026-08-01", 25)
    docs = [BASE, early_start, late_start]
    assert governing(docs, "G", "PPO", "2026-07-15", PT).unit.doc.name == "Signed last"
    g = governing(docs, "G", "PPO", "2026-08-15", PT)
    assert g.unit is None and "Signed last" in g.problem and "Signed first" in g.problem


def test_conflicting_twins_on_one_day():
    a = visits("A", "amendment", "2026-03-01", "2026-04-01", 20)
    b = visits("B", "amendment", "2026-03-01", "2026-04-01", 25)
    assert governing([BASE, a, b], "G", "PPO", "2026-05-01", PT).unit is None


def test_late_change_to_a_finished_plan_year_is_a_conflict_with_the_restated_text():
    restated = visits("New base", "plan document", "2026-11-01", "2027-01-01", 30)
    late = visits("Late", "amendment", "2027-02-01", "2026-10-01", 20)
    docs = [BASE, restated, late]
    assert "20 visits" in governing(docs, "G", "PPO", "2026-12-01", PT).unit.text
    assert governing(docs, "G", "PPO", "2027-03-01", PT).unit is None


def test_no_document_reaches_the_date():
    g = governing(DOCS, LF, "PPO", "2024-06-01", PT)
    assert g.unit is None and "2024-06-01" in g.problem


def test_history_names_the_state_of_each_wording():
    got = [(h["doc"], h["state"]) for h in history(DOCS, LF, "PPO", "2026-05-12", "3.3")]
    assert got == [("Larkspur Foods plan document 2025", "replaced"), ("Larkspur Foods plan document 2026", "in force"),
                   ("Larkspur Foods Amendment 4", "not started")]


@pytest.mark.parametrize("test", [t for t in GOLDEN if not t["silent"]], ids=lambda t: t["id"])
def test_each_approved_answer_rests_on_the_wording_in_force(test):
    name, key = test["basis"].split(" | ")
    unit = governing(DOCS, test["group"], test["option"], test["date"], key).unit
    said = unit.cells.get(test["option"], unit.text).lower()
    assert unit.doc.name == name
    assert test["value"].lower() in said and test["condition"].lower() in said


@pytest.mark.parametrize("text,why", [
    ("", "empty"),
    ("## 3.1 Therapy\nText.", "Document"),
    ("Document: X\nGroup: G\nEffective: 2026-02-31\n\n## 3.1 T\nText.", "2026-02-31"),
    ("Document: X\nGroup: G\nEffective: 2026-02-01\n\nno heading here", "section"),
    ("Document: X\nGroup: G\nKind: memo\nEffective: 2026-02-01\n\n## 3.1 T\nText.", "Kind"),
    ("Document: X\nGroup: G\nKind: amendment\nOptions: PPO\nEffective: 2026-02-01\n\n"
     "## 2.1 S\n| Service | PPO |\n| Visit | $1 | $2 |", "columns"),
    ("Document: X\nGroup: G\nKind: plan document\nEffective: 2026-02-01\n\n## 3.1 T\nText.", "Options"),
])
def test_bad_document_says_what_is_wrong(text, why):
    with pytest.raises(BadDocument, match=why):
        parse(text)
