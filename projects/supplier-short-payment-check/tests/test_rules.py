from shortpay.rules import Fact, Limit, decide

LIMIT = Limit(cents=5000, percent=2.0)


def invoice(qty=200, price=5850, part="HF-2210"):
    return {"no": "5512", "po": "4410", "lines": [{"part": part, "name": "gloves", "unit": "box", "qty": qty, "cents": price}]}


def order(qty=200, price=5850, part="HF-2210"):
    return {"po": "4410", "lines": [{"part": part, "qty": qty, "cents": price}]}


def run(inv=None, po=None, paid=936000, arrived=200, facts=None, limit=LIMIT):
    arrivals = None if arrived is None else {"HF2210": arrived}
    return decide(inv or invoice(), po or order(), paid, arrivals, limit, facts or {})


def fact(agreed, kind="arrival"):
    return {("4410", "HF2210", kind): Fact(agreed=agreed, by="warehouse lead", on="2026-12-14", note="")}


def test_all_three_agree_pays_the_open_amount():
    d = run()
    assert (d.verdict, d.cents) == ("pay", 234000)


def test_missing_boxes_ask_one_exact_question():
    d = run(arrived=160)
    assert d.verdict == "person" and d.cents == 0
    assert "40 box" in d.question.text and "160" in d.question.text and "4410" in d.question.text


def test_answer_yes_pays_and_no_refuses():
    assert (run(arrived=160, facts=fact(True)).verdict, run(arrived=160, facts=fact(True)).cents) == ("pay", 234000)
    no = run(arrived=160, facts=fact(False))
    assert no.verdict == "refuse" and "did not arrive" in no.reason and "confirmed by warehouse lead, came in 14 Dec 2026" in no.reason


def test_no_answer_pays_only_what_is_left_over():
    d = run(paid=500000, arrived=160, facts=fact(False))
    assert (d.verdict, d.cents) == ("pay", 436000)


def test_paid_in_full_is_refused_whatever_the_sheet_says():
    d = run(paid=1170000, arrived=0)
    assert d.verdict == "refuse" and "already paid" in d.reason


def test_price_above_the_order_asks():
    d = run(inv=invoice(price=6200))
    assert d.verdict == "person" and "62.00" in d.question.text and "58.50" in d.question.text
    assert run(inv=invoice(price=6200), facts=fact(False, "price")).verdict == "pay"


def test_billed_more_than_ordered_asks():
    assert run(po=order(qty=150)).verdict == "person"


def test_part_not_on_the_order_asks():
    assert run(po=order(part="ZZ-1")).verdict == "person"


def test_difference_inside_the_limit_does_not_ask():
    assert run(arrived=197).verdict == "pay"  # 175.50 is under 2 % of 11,700
    assert run(arrived=197, limit=Limit(cents=5000, percent=0)).verdict == "person"


def test_without_the_warehouse_sheet_arrival_is_assumed():
    assert run(arrived=None).verdict == "pay"
