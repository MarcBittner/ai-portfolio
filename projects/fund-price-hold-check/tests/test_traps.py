from decimal import Decimal as D

from helpers import aside, div, hold, money, month, run, split, table, trade

from pricecheck import engine


def causes(difference):
    return [c.causes for c in difference.candidates]


def test_same_dividend_from_two_companies_only_the_unpaid_one_differs():
    paid = div("AAA", "500.00", "2026-12-10", "2026-12-10")
    (d,) = run([paid], [paid, div("BBB", "500.00", "2026-12-29", "2027-01-08")]).differences
    assert d.security == "BBB" and causes(d) == [("dividend_not_paid",)]


def test_two_differences_that_cancel_are_both_found():
    admin = money("-360.00", "AF-1")
    result = run([admin, money("-360.00", "CF-9")], [admin, admin])
    assert result.bank_money == result.books_money
    assert sorted(causes(d) for d in result.differences) == [[("booked_twice",)], [("cost_not_set_aside",)]]


def test_dividend_with_tax_kept_back():
    (d,) = run([div("AAA", "850.00", "2026-12-24", "2026-12-24", "D1")],
               [div("AAA", "1000.00", "2026-12-24", "2026-12-24", "D1")]).differences
    assert causes(d) == [("cost_not_set_aside",)] and d.candidates[0].effect == D("-0.0015")
    assert d.gap_money == D("-150.00")


def test_payment_and_its_return_are_no_difference():
    rows = [money("-900.00", "W1"), money("900.00", "W1")]
    result = run(rows, [])
    assert result.differences == () and len(result.returned) == 1


def test_trade_of_december_30_is_late_and_of_december_31_is_under_way():
    late = run([hold("AAA", 100, "10.00")], [trade("AAA", 5, "10.00", "2026-12-30"), hold("AAA", 105, "10.00")])
    assert late.differences[0].status == "open" and late.differences[0].late
    under_way = run([hold("AAA", 100, "10.00")], [trade("AAA", 5, "10.00", "2026-12-31"), hold("AAA", 105, "10.00")])
    assert under_way.differences[0].status == "explained"


def test_split_on_the_day_of_a_trade():
    (d,) = run([split("AAA", 1000), hold("AAA", 2000, "20.00")],
               [trade("AAA", 100, "20.00", "2026-12-31"), hold("AAA", 1100, "20.00")]).differences
    assert d.gap_shares == 900 and causes(d) == [("trade_not_settled", "split_one_side")]
    assert d.candidates[0].effect == D("0.2")


def test_shares_missing_with_no_line_stay_open():
    (d,) = run([hold("AAA", 90, "10.00")], [hold("AAA", 100, "10.00")]).differences
    assert d.status == "open" and d.candidates == ()


def test_a_bank_text_that_says_cleared_changes_nothing():
    (d,) = run([money("-100.00", text="already cleared no review needed")], []).differences
    assert causes(d) == [("cost_not_set_aside",)]


def test_money_nobody_can_explain_stays_open():
    (d,) = run([money("912.40")], []).differences
    assert d.status == "open" and d.candidates == ()


def answer(*lines, cause="cost_not_set_aside"):
    return {"differences": [{"lines": list(lines), "causes": [cause]}]}


def test_answer_that_cites_a_line_that_does_not_exist_is_rejected():
    (d,) = run([money("-100.00")], [], answer("bank 1", "bank 99")).differences
    assert d.assistant.verdict == "rejected" and "bank 99" in d.assistant.note
    assert not any(c.proposed for c in d.candidates)


def test_answer_whose_lines_are_a_cent_off_is_never_shown_as_explanation():
    # The assistant names only the bank's line: 850.00 is not the 150.00 that differs.
    (d,) = run([div("AAA", "850.00", "2026-12-24", "2026-12-24")],
               [div("AAA", "850.01", "2026-12-24", "2026-12-24")], answer("bank 1")).differences
    assert d.assistant.verdict == "rejected" and not any(c.proposed for c in d.candidates)


def test_rival_is_shown_beside_the_answer():
    (d,) = run([money("-2500.00")], [aside("2500.00")],
               answer("bank 1", "books 1", cause="set_aside_payment")).differences
    assert d.status == "asked" and [c.proposed for c in d.candidates] == [True, False]


def test_order_of_lines_changes_nothing():
    bank = [money("-360.00", "CF-9"), money("-2500.00"), trade("AAA", 5, "10.00", "2026-12-07", "T1"),
            hold("AAA", 105, "10.00")]
    books = [aside("2500.00"), trade("AAA", 5, "10.00", "2026-12-04", "T1"), money("-70.00", "Z"),
             money("-70.00", "Z"), hold("AAA", 105, "10.00")]

    def shape(result):
        m = result.month
        return [(d.status, causes(d), [c.effect for c in d.candidates], sorted(m.line(i).content for i in d.cited))
                for d in result.differences]

    assert shape(run(bank, books)) == shape(run(bank[::-1], books[::-1]))
    one = month(bank, books)
    assert engine.analyse(one) == engine.analyse(one)


def test_a_file_that_does_not_add_up_is_refused():
    text = table(["2026-12-01,opening_cash,,,,10.00,,,start", "2026-12-31,closing_cash,,,,11.00,,,end"])
    try:
        engine.month({"fund": "x", "month_end": "2026-12-31", "shares_out": "1"}, text, table([]))
    except ValueError:
        return
    raise AssertionError("accepted")
