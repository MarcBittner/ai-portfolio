import random

import pytest
from build import SHIFT, make, money, reasons, run

from guardforce.tables import CaseError, parse_time, read_case, stamp


def test_a_clean_shift_is_paid_in_full():
    r = run()
    assert money(r) == (48000, 0, 0)
    assert r["findings"] == []
    assert r["step"]["code"] == "none"


def test_the_card_lapses_at_midnight_in_the_middle_of_the_shift():
    # 22:00 to 24:00 paid, 2 h x $60; 00:00 to 06:00 disputed, 6 h x $60.
    r = run(credentials=["1,guard_card,2026-01-01,2026-12-08,"])
    assert money(r) == (12000, 36000, 0)
    assert reasons(r) == {"unqualified": 36000}
    assert r["cover"]["unqualified"] == 360


def test_lateness_inside_the_grace_is_paid_and_one_minute_more_counts_in_full():
    assert money(run(records=["1,G,2026-12-08 22:07,2026-12-09 06:00,reader"])) == (48000, 0, 0)
    r = run(records=["1,G,2026-12-08 22:08,2026-12-09 06:00,reader"])
    assert money(r) == (47200, 800, 0)
    assert r["cover"]["open"] == 8


def test_no_badge_read_while_the_reader_was_down_is_held_not_disputed():
    records = ["1,G,2026-12-08 22:00,2026-12-09 01:00,reader", "1,G,2026-12-09 04:00,2026-12-09 06:00,reader"]
    down = ["North,2026-12-09 01:00,2026-12-09 04:00,INC-1"]
    assert money(run(records=records)) == (30000, 18000, 0)
    r = run(records=records, outages=down)
    assert money(r) == (30000, 0, 18000)
    assert r["cover"]["unproven"] == 180 and r["cover"]["open"] == 0
    assert r["step"]["code"] == "none"
    assert r["worst"]["step"]["code"] == "cure"
    assert r["worst"]["disputed"] == 18000


def test_an_outage_does_not_excuse_an_officer_recorded_somewhere_else():
    r = run(records=["1,X,2026-12-08 22:00,2026-12-09 06:00,reader"], outages=["North,2026-12-08 22:00,2026-12-09 06:00,"])
    assert reasons(r) == {"not_worked": 48000}


def test_proof_moves_only_the_hours_it_covers():
    records = ["1,G,2026-12-08 22:00,2026-12-09 01:00,reader", "1,G,2026-12-09 04:00,2026-12-09 06:00,reader"]
    down = ["North,2026-12-09 01:00,2026-12-09 04:00,INC-1"]
    proof = {"kind": "proof", "line": "1", "from": "2026-12-09 01:00", "to": "2026-12-09 03:00", "reference": "sheet"}
    assert money(run(records=records, outages=down, rulings=[proof])) == (42000, 0, 6000)
    none = {"kind": "no_proof", "line": "1", "reference": "asked twice"}
    r = run(records=records, outages=down, rulings=[proof, none])
    assert money(r) == (42000, 6000, 0)
    assert r["cover"]["open"] == 60


def test_a_missing_clock_out_is_held():
    assert money(run(records=["1,G,2026-12-08 22:00,,reader"])) == (0, 0, 48000)


def test_one_officer_billed_on_two_posts_is_paid_where_the_record_puts_them():
    posts = ["G,Gate,North,yes,1,Tue,22:00,06:00,60.00,guard_card", "D,Dock,North,no,1,Tue,22:00,06:00,60.00,guard_card"]
    lines = [f"1,1,D,{SHIFT},8,REG,60,480", f"2,1,G,{SHIFT},8,REG,60,480"]
    r = run(posts=posts, invoice=lines)
    assert money(r) == (48000, 48000, 0)
    assert [(f["line"], f["reason"]) for f in r["findings"] if f["line"]] == [("1", "double_billed")]
    assert r["cover"]["open"] == 480


def test_two_records_at_the_same_time_prove_neither():
    r = run(records=[f"1,G,{SHIFT},reader", "1,D,2026-12-08 23:00,2026-12-09 00:00,reader"])
    assert money(r) == (42000, 0, 6000)


def test_the_gap_nobody_billed_is_found_and_credited():
    # The vendor bills honestly up to 05:00, so no line is wrong. 1 h x $150 credit.
    r = run(records=["1,G,2026-12-08 22:00,2026-12-09 05:00,reader"],
            invoice=["1,1,G,2026-12-08 22:00,2026-12-09 05:00,7,REG,60,420"])
    assert money(r) == (42000, 0, 0)
    assert r["money"]["credit"] == 4200  # $150, capped at 10 % of the $420 bill
    assert [f["reason"] for f in r["findings"]] == ["open_unbilled"]
    r = run(records=["1,G,2026-12-08 22:00,2026-12-09 05:45,reader"],
            invoice=["1,1,G,2026-12-08 22:00,2026-12-09 05:45,7.75,REG,60,465"])
    assert r["money"]["credit"] == 3750 and r["money"]["pay_now"] == 42750


def test_more_officers_than_ordered_until_someone_approves():
    two = dict(records=[f"1,G,{SHIFT},reader", f"2,G,{SHIFT},reader"],
               invoice=[f"1,1,G,{SHIFT},8,REG,60,480", f"2,2,G,{SHIFT},8,REG,60,480"])
    assert reasons(run(**two)) == {"over_headcount": 48000}
    assert money(run(**two, approvals=[f"EV-1,G,{SHIFT},1,no"])) == (96000, 0, 0)


def test_the_unqualified_officer_does_not_push_out_the_replacement():
    r = run(records=[f"3,G,{SHIFT},reader", f"2,G,{SHIFT},reader"],
            invoice=[f"1,3,G,{SHIFT},8,REG,60,480", f"2,2,G,{SHIFT},8,REG,60,480"])
    assert [(f["line"], f["reason"]) for f in r["findings"]] == [("1", "unqualified")]
    assert r["cover"]["covered"] == 480


def test_overtime_pays_the_contract_rate_unless_approved():
    line = [f"1,1,G,{SHIFT},8,OT,90,720"]
    assert money(run(invoice=line)) == (48000, 24000, 0)
    assert money(run(invoice=line, approvals=[f"OT-1,G,{SHIFT},0,yes"])) == (72000, 0, 0)
    # Approved, but billed over time and a half.
    assert money(run(invoice=[f"1,1,G,{SHIFT},8,OT,100,800"], approvals=[f"OT-1,G,{SHIFT},0,yes"])) == (72000, 8000, 0)


def test_the_holiday_rate_applies_to_the_holiday_minutes_only():
    r = run(invoice=[f"1,1,G,{SHIFT},8,HOL,90,720"], terms={"holidays": "2026-12-09"})
    assert money(r) == (12000 + 54000, 6000, 0)


def test_no_minute_is_disputed_twice():
    # Lapsed card, wrong rate and wrong sum on one line: 8 h x $70 = $560, billed $600.
    r = run(credentials=["1,guard_card,2026-01-01,2026-12-08,"], invoice=[f"1,1,G,{SHIFT},8,REG,70,600"])
    assert reasons(r) == {"unqualified": 42000, "rate": 2000, "arithmetic": 4000}
    assert money(r) == (12000, 48000, 0)


def test_an_unbilled_meal_break_is_set_against_the_missing_minutes():
    r = run(records=["1,G,2026-12-08 22:00,2026-12-09 02:00,reader", "1,G,2026-12-09 02:30,2026-12-09 06:00,reader"],
            invoice=[f"1,1,G,{SHIFT},7.5,REG,60,450"])
    assert money(r) == (45000, 0, 0)
    assert r["cover"]["open"] == 30


def test_a_line_that_adds_up_to_less_is_never_paid_above_what_was_billed():
    assert money(run(invoice=[f"1,1,G,{SHIFT},8,REG,60,400"])) == (40000, 0, 0)


def test_hours_that_do_not_fit_between_start_and_end():
    assert reasons(run(invoice=[f"1,1,G,{SHIFT},9,REG,60,540"])) == {"hours": 6000}


def test_a_shift_outside_the_invoice_week_is_disputed():
    r = run(invoice=["1,1,G,2026-12-01 22:00,2026-12-02 06:00,8,REG,60,480"])
    assert r["findings"][0]["reason"] in ("outside_period", "open_unbilled")
    assert reasons(r)["outside_period"] == 48000


def test_paying_anyway_moves_the_money_but_not_the_cover():
    r = run(credentials=["1,guard_card,2026-01-01,2026-12-08,"],
            rulings=[{"kind": "pay_anyway", "line": "1", "reason": "unqualified", "reference": "agreed"}])
    assert money(r) == (48000, 0, 0)
    assert r["cover"]["unqualified"] == 360


def test_step_follows_the_contract_thresholds():
    late = ["1,G,2026-12-08 23:00,2026-12-09 06:00,reader"]
    assert run(records=late)["step"]["code"] == "warning"
    assert run(records=late, terms={"cure_minutes": 59})["step"]["code"] == "cure"
    noncritical = ["G,Gate,North,no,1,Tue,22:00,06:00,60.00,guard_card"]
    r = run(records=late, posts=noncritical, terms={"cure_minutes": 59})
    assert r["step"]["code"] == "warning" and r["money"]["credit"] == 0


@pytest.mark.parametrize(("table", "row", "words"), [
    ("invoice", "1,1,G,2026-12-09 06:00,2026-12-08 22:00,8,REG,60,480", "after"),
    ("invoice", f"1,1,G,{SHIFT},eight,REG,60,480", "number"),
    ("invoice", f"1,1,G,{SHIFT},8,REG,NaN,480", "number"),
    ("invoice", f"1,1,G,{SHIFT},8,REG,-60,480", "number"),
    ("invoice", f"1,1,G,{SHIFT},8,DBL,60,480", "REG"),
    ("invoice", "1,1,G,2026-13-08 22:00,2026-12-09 06:00,8,REG,60,480", "time"),
    ("posts", "G,Gate,North,maybe,1,Tue,22:00,06:00,60.00,guard_card", "yes or no"),
    ("posts", "G,Gate,North,yes,1,Someday,22:00,06:00,60.00,guard_card", "days"),
])
def test_bad_rows_are_named_by_table_and_row(table, row, words):
    with pytest.raises(CaseError) as e:
        read_case(make(**{table: [row]}))
    p = e.value.problems[0]
    assert p["table"] == table and p["row"] == 2 and words in p["message"]


def test_repeated_line_numbers_and_missing_columns_are_refused():
    with pytest.raises(CaseError, match="twice"):
        read_case(make(invoice=[f"1,1,G,{SHIFT},8,REG,60,480"] * 2))
    case = make()
    case["tables"]["invoice"] = "line,officer\n1,1"
    with pytest.raises(CaseError, match="column"):
        read_case(case)


def test_us_dates_dollar_signs_and_semicolons_are_read():
    case = make()
    case["tables"]["invoice"] = ("\ufeffLine;Officer;Post;Start;End;Hours;Type;Rate;Amount\n"
                                 "1;1;G;12/08/2026 22:00;12/09/2026 06:00;8;reg;$60.00;$480.00\n")
    assert read_case(case).lines[0].amount == 48000


def test_an_outage_at_a_site_that_no_post_order_names_is_pointed_out():
    r = run(outages=["Nroth,2026-12-09 01:00,2026-12-09 04:00,INC-1"])
    assert "Nroth" in r["notes"][0]
    assert run(outages=["North,2026-12-09 01:00,2026-12-09 04:00,INC-1"])["notes"] == []


def test_the_parts_add_up_to_the_bill_on_random_weeks():
    pick = random.Random(7)
    start = parse_time("2026-12-07 06:00")

    def window():
        a = start + pick.randint(-300, 2500)
        return f"{stamp(a)},{stamp(a + pick.randint(1, 900))}"

    for _ in range(300):
        r = run(posts=[f"{p},{p},North,yes,{pick.randint(1, 2)},daily,{pick.randint(0, 23)}:00,6:30,40,guard_card"
                       for p in "GD"],
                invoice=[f"{n},{pick.randint(1, 3)},{pick.choice('GDX')},{window()},{pick.randint(0, 1600) / 100},"
                         f"{pick.choice(['REG', 'OT', 'HOL'])},{pick.randint(20, 90)},{pick.randint(0, 90000) / 100}"
                         for n in range(pick.randint(1, 8))],
                records=[f"{pick.randint(1, 3)},{pick.choice('GD')},{window()},reader" for _ in range(pick.randint(0, 8))],
                outages=[f"North,{window()},"], approvals=[f"A,{pick.choice('GD')},{window()},1,yes"])
        payable, disputed, _ = money(r)
        assert min(min(x["payable"], x["disputed"], x["held"]) for x in r["lines"]) >= 0
        assert disputed == sum(f["cents"] for f in r["findings"] if f["kind"] == "dispute")
        assert 0 <= r["money"]["credit"] <= payable
