import pytest

from fluxtie.ledger import Books, Line, as_csv, cents, money, parse


def line(i, month, account, party, amount, source="BILL", ref="", memo=""):
    return Line(str(i), f"2026-{month}-15", account, party, source, ref, memo, amount * 100)


def test_cents_are_exact():
    assert [cents(x) for x in ("1,250.10", "$0.07", "(30.5)", "-3")] == [125010, 7, -3050, -300]
    for bad in ("", "1e5", "12.345", "abc", "nan"):
        with pytest.raises(ValueError, match="not a number"):
            cents(bad)
    assert money(-125010) == "-$1,250.10" and money(3000000) == "$30,000"


def test_change_by_hand():
    b = Books([line(1, "10", "Rent", "L", 100), line(2, "11", "Rent", "L", 130), line(3, "11", "Rent", "M", -10)])
    assert b.change(b.accounts["Rent"]) == 2000


def test_only_the_two_latest_months_count():
    b = Books([line(1, "09", "Rent", "L", 999), line(2, "10", "Rent", "L", 1), line(3, "11", "Rent", "L", 2)])
    assert (b.prior, b.current, len(b.lines)) == ("2026-10", "2026-11", 2)


def test_a_bill_posted_twice_is_found_until_it_is_corrected():
    rows = [line(0, "10", "Rent", "L", 30, ref="R10"), line(1, "11", "Rent", "L", 30, ref="R11"),
            line(2, "11", "Rent", "L", 30, ref="R11")]
    assert [x.id for x in Books(rows).duplicate(rows)] == ["1", "2"]
    rows.append(line(3, "11", "Rent", "L", -30, "CORRECTION", "R11"))
    assert Books(rows).duplicate(rows) == []


def test_two_bills_of_one_amount_with_two_numbers_are_not_a_duplicate():
    rows = [line(0, "10", "Rent", "L", 30, ref="R10"), line(1, "11", "Rent", "L", 30, ref="R11"),
            line(2, "11", "Rent", "L", 30, ref="R12")]
    assert Books(rows).duplicate(rows) == []


def test_accrual_that_was_never_reversed():
    rows = [line(1, "10", "Ins", "I", 14, "ACCRUAL", "P1"), line(2, "11", "Ins", "I", 14, "BILL", "P1"),
            line(3, "11", "Ins", "I", 14, "ACCRUAL", "P2")]
    assert [x.id for x in Books(rows).unreversed(rows)] == ["1", "2"]
    rows.append(line(4, "11", "Ins", "I", -14, "REVERSAL", "P1"))
    assert Books(rows).unreversed(rows) == []


def test_cost_that_moved_between_accounts():
    rows = [line(1, "10", "Marketing", "Expo", 9), line(2, "11", "Travel", "Expo", 9), line(3, "11", "Travel", "Air", 2)]
    b = Books(rows)
    assert {x.id for x in b.moved("Travel", "Expo")} == {"1", "2"}
    assert b.moved("Travel", "Air") == []


def test_stamp_changes_with_the_lines():
    rows = [line(1, "10", "Rent", "L", 1), line(2, "11", "Rent", "L", 2)]
    before = Books(rows).stamp("Rent")
    assert Books(rows[::-1]).stamp("Rent") == before
    assert Books([*rows, line(3, "11", "Rent", "L", 5)]).stamp("Rent") != before


def test_csv_round_trip():
    rows = [line(1, "10", "Rent", "L", 1, memo='a "b", c'), line(2, "11", "Rent", "L", -2)]
    assert parse(as_csv(rows)) == rows


HEAD = "id,date,account,counterparty,source,ref,memo,amount\n"


@pytest.mark.parametrize(("text", "says"), [
    ("", "Missing: id"), (HEAD, "two months"), (HEAD + "1,11/30/2026,A,B,BILL,,,5\n", "Line 2: date"),
    (HEAD + "1,2026-10-01,A,B,BILL,,,five\n", "Line 2: amount"), (HEAD + "1,2026-10-01,A,B,BILL,,5\n", "7 values"),
    (HEAD + "1,2026-10-01,A,B,BILL,,,5\n1,2026-11-01,A,B,BILL,,,5\n", "id of its own"),
])
def test_bad_files_get_a_reason(text, says):
    with pytest.raises(ValueError, match=says):
        parse(text)
