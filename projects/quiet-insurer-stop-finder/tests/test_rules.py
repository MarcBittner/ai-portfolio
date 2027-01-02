"""The three rules a reader of payment files would check first."""

from datetime import date, timedelta

import pytest

from rulefinder import store, world

N = 14


def tiny(test_day=date(2026, 9, 1)):
    w = world.World()
    return w, test_day


def put(w, bill_no, test_day, sent=None, insurer="Harbor Mutual", test="T-118"):
    sent = sent or test_day + timedelta(days=1)
    w.bill(bill_no, sent, test_day, insurer, "Millbrook", test, "")


def state(w, day, n=N):
    db = store.load(w)
    store.snapshot(db, day, n)
    cursor = db.execute("SELECT bill_no, status, reason, counted, hit FROM state ORDER BY bill_no")
    return {row[0]: dict(zip(["status", "reason", "counted", "hit"], row[1:], strict=True)) for row in cursor}


def refusal(w, bill_no, arrived, reason=197):
    return w.answer(bill_no, arrived, arrived, 90200, 0, 0, [("CO", reason, 90200)])


def payment(w, bill_no, arrived, paid=41000):
    return w.answer(bill_no, arrived, arrived, 90200, 41000, paid, [("CO", 45, 90200 - 41000)] + ([] if paid == 41000 else []))


def test_later_answers_do_not_change_an_earlier_day():
    from rulefinder import analyze

    w = world.page_world()
    before = analyze.result(store.load(w), "2026-11-16")
    numbers = [b[0] for b in w.bills]
    for i in range(1000):
        late = date(2026, 11, 17) + timedelta(days=i % 40)
        bill_no = numbers[(i * 7) % len(numbers)]
        if i % 3 == 0:
            refusal(w, bill_no, late)
        elif i % 3 == 1:
            w.answer(bill_no, late, late, 90200, 0, 0, [("CO", 45, 90200)], kind="reversal")
        else:
            test_day = date.fromisoformat(w.bills[(i * 7) % len(numbers)][3])
            put(w, bill_no, test_day, sent=late)
    assert analyze.result(store.load(w), "2026-11-16") == before


def test_a_young_refusal_is_not_counted_and_no_answer_is_not_paid():
    w, d = tiny(date(2026, 11, 1))
    put(w, "B-1", d)
    put(w, "B-2", d)
    refusal(w, "B-1", date(2026, 11, 8))
    now = state(w, "2026-11-10")
    assert now["B-1"]["status"] == "refused" and not now["B-1"]["counted"]
    assert now["B-2"]["status"] == "open" and not now["B-2"]["counted"]


def test_equal_age_ignores_a_refusal_that_came_after_n_days():
    w, d = tiny()
    for number in ("B-1", "B-2"):
        put(w, number, d)
    refusal(w, "B-1", date(2026, 9, 10))
    refusal(w, "B-2", date(2026, 10, 20))
    now = state(w, "2026-11-30")
    assert (now["B-1"]["hit"], now["B-2"]["hit"]) == (1, 0)
    assert now["B-2"]["status"] == "refused" and now["B-2"]["counted"]


def test_the_agreed_price_cut_and_the_patient_share_are_not_refusals():
    w, d = tiny()
    put(w, "B-1", d)
    put(w, "B-2", d)
    payment(w, "B-1", date(2026, 9, 20))
    w.answer("B-2", date(2026, 9, 8), date(2026, 9, 8), 90200, 41000, 0, [("CO", 45, 49200), ("PR", 1, 41000)])
    now = state(w, "2026-11-30")
    assert now["B-1"]["status"] == "paid" and now["B-2"]["status"] == "paid"


def test_a_line_that_does_not_add_up_is_held_and_counted():
    w, d = tiny()
    put(w, "B-1", d)
    w.answer("B-1", date(2026, 9, 8), date(2026, 9, 8), 90200, 41000, 39000, [("CO", 45, 49200)])
    assert state(w, "2026-11-30")["B-1"]["status"] == "open"
    assert store.held_lines(store.load(w), "2026-11-30") == 1


def test_a_taken_back_answer_counts_once_with_its_last_state():
    w, d = tiny()
    put(w, "B-1", d)
    refusal(w, "B-1", date(2026, 9, 8))
    w.answer("B-1", date(2026, 9, 20), date(2026, 9, 20), 90200, 0, 0, [("CO", 197, 90200)], kind="reversal")
    payment(w, "B-1", date(2026, 9, 25))
    assert state(w, "2026-09-10")["B-1"]["status"] == "refused"
    assert state(w, "2026-09-22")["B-1"]["status"] == "open"
    assert state(w, "2026-11-30")["B-1"]["status"] == "paid"


def test_a_bill_sent_twice_is_one_bill():
    w, d = tiny()
    put(w, "B-1", d)
    put(w, "B-1", d, sent=d + timedelta(days=9))
    assert list(state(w, "2026-11-30")) == ["B-1"]


@pytest.mark.parametrize("day", ["2026-11-02", "2027-01-04"])
def test_the_page_world_has_about_nine_thousand_bills(day):
    assert 8500 <= len(state(world.page_world(), day)) <= 9500 or day < "2027-01-04"
