import pytest
from helpers import COLLEGES, PEOPLE, WORK, book, college, person, work

from promise.errors import InputError
from promise.tables import parse_book


def problems(people=None, colleges=None, items=None, start="2026-10-05"):
    with pytest.raises(InputError) as e:
        parse_book(start, "\n".join([PEOPLE, *(people or [person()])]),
                   "\n".join([COLLEGES, *(colleges or [college()])]), "\n".join([WORK, *(items or [work("a", 5)])]))
    return e.value.problems


def test_cells_copied_from_a_spreadsheet_work_as_well():
    row = work("a", 5, due="10/9/2026")
    tabs = [t.replace(",", "\t") for t in (f"{PEOPLE}\n{person()}", f"{COLLEGES}\n{college()}", f"{WORK}\n{row}")]
    b = parse_book("2026-10-05", *tabs)
    assert b.work[0].due.isoformat() == "2026-10-09" and b.people[0].week_hours == [20, 20, 20, 20]


def test_every_fault_is_named_with_its_row():
    found = problems(items=[work("a", "ten"), work("a", 5, due="Friday"), work("c", 5, risk="huge", owner="Zed")])
    assert found[0].startswith("work, row 3: id 'a' is there twice") and len(found) == 5
    assert any("work, row 2: hours must be a number" in p for p in found)
    assert any("work, row 3: due must be a date" in p for p in found)
    assert any("'Zed' is not in the people table" in p for p in found)


@pytest.mark.parametrize("hours", ["nan", "inf", "-1", "1e9", ""])
def test_odd_numbers_are_refused(hours):
    assert "hours must be a number" in problems(items=[work("a", hours)])[0]


def test_dates_that_make_no_sense_are_refused():
    assert "before the week starts" in problems(items=[work("a", 5, due="2026-10-02")])[0]
    assert "is not after the due date" in problems(items=[work("a", 5, to="2026-10-08")])[0]
    assert "Monday" in problems(start="2026-10-06")[0]


def test_missing_columns_and_empty_tables_are_named():
    with pytest.raises(InputError) as e:
        parse_book("2026-10-05", "", "college\nNorth", "id,college\na,North")
    assert "people: the table is empty." in e.value.problems and "Missing: covers" in e.value.problems[1]


def test_work_due_after_four_weeks_is_left_out_and_named():
    b = book([person()], [college()], [work("a", 5), work("far", 5, due="2026-11-02")])
    assert [i.id for i in b.work] == ["a"] and "far" in b.warnings[0]


def test_a_weekend_date_counts_as_the_friday_before():
    assert book([person()], [college()], [work("a", 5, due="2026-10-11")]).work[0].due.isoformat() == "2026-10-09"
