"""One account worked out by hand: Legal 10 -> 41, Interim staff 18 -> 0, Consultant 0 -> 20. Change +33 (thousand)."""
import pytest

from fluxtie.checks import check, needs_answer, same_words
from fluxtie.ledger import Books, Line


def line(i, month, party, amount, source="BILL", ref="", memo="", account="Fees"):
    return Line(str(i), f"2026-{month}-15", account, party, source, ref, memo, amount * 1000_00)


ROWS = [line(1, "10", "Brill Legal", 10, memo="Monthly retainer"), line(2, "11", "Brill Legal", 10, memo="Monthly retainer"),
        line(3, "11", "Brill Legal", 31, memo="Office lease negotiation"), line(4, "10", "Interim Co", 18),
        line(5, "11", "Consultant Co", 20, memo="Billing system rollout"),
        line(6, "11", "Airline", 1, account="Travel"), line(7, "10", "Airline", 1, account="Travel")]


def books(extra=()):
    return Books([*ROWS, *extra])


def driver(kind, lines, amount, text, quote=None):
    return {"kind": kind, "lines": lines, "amount": amount, "text": text, "quote": quote}


def good():
    return [
        driver("higher", ["1", "2", "3"], "31000", "Brill Legal is up $31,000. The bill reads \"Office lease negotiation\".",
               {"line": "3", "words": "Office lease negotiation"}),
        driver("stopped", ["4"], "-18000", "Nothing from Interim Co this month, $18,000 less."),
        driver("new", ["5"], "20000", "Consultant Co is new at $20,000 for \"Billing system rollout\".",
               {"line": "5", "words": "Billing system rollout"}),
    ]


def failed(drivers, account="Fees", extra=(), allowed=1000_00, threshold=5000_00):
    r = check(books(extra), account, {"drivers": drivers}, allowed, threshold)
    return {c["id"] for c in r["checks"] if not c["ok"]}


def test_a_true_draft_passes_and_ties_to_the_cent():
    r = check(books(), "Fees", {"drivers": good()}, 1000_00, 5000_00)
    assert all(c["ok"] for c in r["checks"])
    assert (r["change"], r["explained"], r["unexplained"]) == (33000_00, 33000_00, 0)


def test_missing_driver_leaves_the_change_uncovered():
    assert failed(good()[:1] + good()[2:]) == {"covered", "hidden"}


def test_two_moves_that_cancel_are_not_hidden_by_the_net():
    # -18 and +20 leave only 2 thousand open. With 2 thousand allowed the net passes, the netting check does not.
    assert failed(good()[:1], allowed=2000_00) == {"hidden"}


def test_wrong_amount():
    d = good()
    d[0]["amount"] = "30000"
    assert "amounts" in failed(d)


def test_citing_only_this_month_overstates_the_change():
    d = good()
    d[0].update(lines=["2", "3"], amount="41000", text="Brill Legal cost $41,000.", quote=None)
    assert {"covered", "hidden"} & failed(d)


def test_line_of_another_account_and_invented_line():
    for ghost in ("6", "999"):
        d = good()
        d[1]["lines"] = ["4", ghost]
        assert "lines" in failed(d)


def test_line_used_twice():
    d = good()
    d[2]["lines"] = ["5", "4"]
    assert "once" in failed(d)


def test_kind_must_be_true():
    d = good()
    d[0]["kind"] = "new"
    assert failed(d) == {"kind"}


def test_a_reason_the_ledger_does_not_hold():
    d = good()
    d[1]["text"] = "Interim Co is $18,000 lower because the project finished early."
    assert failed(d) == {"reason"}


def test_a_quote_must_be_in_the_line_and_in_the_sentence():
    d = good()
    d[0]["quote"]["words"] = "Merger advice"
    assert "reason" in failed(d)
    d = good()
    d[0]["text"] = "Brill Legal is up $31,000 for merger advice."
    assert "reason" in failed(d)


def test_direction_number_and_name_in_the_sentence():
    for text in ("Interim Co rose by $18,000.", "Nothing from Interim Co, $19,000 less.",
                 "Nothing from Interim Co or Brill Legal, $18,000 less."):
        d = good()
        d[1]["text"] = text
        assert failed(d) == {"words"}, text


@pytest.mark.parametrize("drivers", [[], "text", [None], [{}], [{"kind": "new"}], [driver("new", "5", "x", 7)],
                                     [driver("new", [["5"]], None, None, "q")]])
def test_nonsense_is_refused_and_never_crashes(drivers):
    assert failed(drivers)


def test_what_a_person_must_answer():
    r = check(books(), "Fees", {"drivers": good()}, 1000_00, 5000_00)
    asks = [needs_answer(books(), "Fees", d, 5000_00) for d in r["drivers"]]
    assert asks[0] is None  # this month's memo says what is new
    assert "Interim Co" in asks[1]
    assert asks[2] is None


def test_a_memo_that_was_there_last_month_too_explains_nothing():
    d = driver("higher", ["1", "2", "3"], "31000", "Brill Legal is up $31,000, \"Monthly retainer\".",
               {"line": "2", "words": "Monthly retainer"})
    r = check(books(), "Fees", {"drivers": [d, *good()[1:]]}, 1000_00, 5000_00)
    assert "Brill Legal" in needs_answer(books(), "Fees", r["drivers"][0], 5000_00)


def test_book_errors_are_recognised_as_kinds():
    rows = [line(20, "10", "Lessor", 30, ref="A"), line(21, "11", "Lessor", 30, ref="B"), line(22, "11", "Lessor", 30, ref="B")]
    b = Books([Line(**{**x.__dict__, "account": "Rent"}) for x in rows])
    d = driver("duplicate", ["20", "21", "22"], "30000", "Bill B from Lessor is posted twice, $30,000 too much.")
    r = check(b, "Rent", {"drivers": [d]}, 1000_00, 5000_00)
    assert all(c["ok"] for c in r["checks"]), r["checks"]
    d["kind"] = "unreversed"
    assert not all(c["ok"] for c in check(b, "Rent", {"drivers": [d]}, 1000_00, 5000_00)["checks"])


def test_a_month_name_is_not_news():
    assert same_words("Usage November", "Usage October")
    assert same_words("November", "Monthly fee")
    assert not same_words("Lease negotiation", "Monthly retainer")
