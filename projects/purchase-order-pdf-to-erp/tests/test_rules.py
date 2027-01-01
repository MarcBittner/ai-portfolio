from decimal import Decimal

from poerp.data import INITIAL_STOCK, MAILS
from poerp.pdfgen import make_pdf
from poerp.reader import read
from poerp.rules import evaluate


def run(mail, decisions=None, stock=None, **changes):
    order = {**MAILS[mail][1], **changes}
    return evaluate(read(make_pdf(order)), stock or INITIAL_STOCK, decisions or {})


def held(result):
    return {line["n"]: [h["rule"] for h in line["holds"]] for line in result["lines"] if line["status"] == "held"}


def test_one_old_price_holds_one_line_and_not_the_rest():
    result = run("m1")
    assert result["held"] is None
    assert held(result) == {7: ["price"]}
    assert sum(line["status"] == "clean" for line in result["lines"]) == 11
    reason = result["lines"][6]["holds"][0]["reason"]
    assert "14.20" in reason and "15.10" in reason
    assert [a["action"] for a in result["lines"][6]["actions"]] == ["agreed_price", "ask", "reject"]


def test_taking_the_agreed_price_sends_the_line_at_that_price():
    line = run("m1", {7: "agreed_price"})["lines"][6]
    assert line["status"] == "clean" and line["send_price"] == "15.10" and line["price"] == "14.20"


def test_ask_and_reject_keep_the_line_out():
    assert run("m1", {7: "ask"})["lines"][6]["status"] == "asked"
    assert run("m1", {7: "reject"})["lines"][6]["status"] == "rejected"


def test_more_than_the_stock_is_held_and_can_ship_what_is_there():
    result = run("m5")
    assert held(result) == {1: ["stock"]}
    assert result["lines"][0]["actions"][0]["action"] == "ship_stock"
    line = run("m5", {1: "ship_stock"})["lines"][0]
    assert line["status"] == "clean" and line["send_qty"] == 60


def test_two_lines_of_one_item_share_the_stock():
    result = run("m5", lines=[["NX-500", 40, "BX", "41.00"], ["NX-500", 40, "BX", "41.00"]])
    assert held(result) == {2: ["stock"]}


def test_pieces_count_against_boxes_and_unknown_numbers_are_held():
    result = run("m7")
    assert held(result) == {2: ["unit"], 4: ["item"]}
    assert result["lines"][0]["qty_ea"] == 40 and result["lines"][0]["status"] == "clean"


def test_own_item_numbers_go_through_the_cross_reference():
    result = run("m2")
    assert held(result) == {} and result["lines"][0]["sku"] == "NX-100"


def test_a_line_that_does_not_multiply_is_held():
    assert held(run("m2", amounts={0: "999.00"})) == {1: ["arithmetic"]}


def test_a_total_that_does_not_add_up_holds_the_whole_order():
    result = run("m2", total="12.00")
    assert result["held"] and "total" in result["held"].lower()
    assert Decimal(result["printed_total"]) == Decimal("12.00")
