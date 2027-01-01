import pytest

from partdesk import checks, rules
from partdesk.catalog import PARTS

SERIAL, KIND = "WR4-0118", "proximity sensor"


@pytest.fixture
def right():
    return rules.expected(SERIAL, KIND).order


@pytest.fixture
def old(right):
    return next(p.part_number for p in PARTS.values() if p.replaced_by == right)


def stock_call(number, on_hand=None, error=False):
    result = "warehouse timed out" if error else {"part_number": number, "on_hand": on_hand}
    return {"tool": "get_stock", "arguments": {"part_number": number}, "result": result, "is_error": error}


def answer(order, alternative="none", stock="0", why="It fits."):
    return f"{why}\nORDER: {order}\nALTERNATIVE: {alternative}\nSTOCK: {stock}"


def failed(text, calls, serial=SERIAL, kind=KIND):
    return {c["name"] for c in checks.check(serial, kind, text, calls) if not c["ok"]}


def test_right_answer_passes(right):
    assert failed(answer(right), [stock_call(right, 0)]) == set()


def test_old_number_as_order_fails_part_and_replaced(old):
    assert {"part number", "no replaced part offered"} <= failed(answer(old, stock="unknown"), [])


def test_old_number_as_alternative_fails(right, old):
    assert failed(answer(right, alternative=old), [stock_call(right, 0)]) == {"no replaced part offered"}


def test_wrong_range_fails_the_serial_check():
    other = rules.expected("WR4-0417", "drive belt").order
    assert "fits this serial" in failed(answer(other, stock="unknown"), [], "WR4-0299", "drive belt")


def test_stock_figure_no_tool_returned_fails(right):
    assert failed(answer(right, stock="7"), [stock_call(right, 0)]) == {"stock from a tool"}


def test_stock_figure_without_any_stock_call_fails(right):
    assert "stock from a tool" in failed(answer(right, stock="0"), [])


def test_invented_stock_in_the_prose_fails(right):
    text = answer(right, why="We have 12 in stock.")
    assert failed(text, [stock_call(right, 0)]) == {"stock from a tool"}


def test_outage_must_read_unknown():
    order = rules.expected("FL7-0363", "air filter").order
    call = stock_call(order, error=True)
    assert failed(answer(order, stock="unknown"), [call], "FL7-0363", "air filter") == set()
    assert failed(answer(order, stock="4"), [call], "FL7-0363", "air filter") == {"stock from a tool"}


def test_unknown_serial_must_name_no_part(right):
    assert failed(answer("none", stock="unknown"), [], "WR4-1290") == set()
    assert "part number" in failed(answer(right, stock="unknown"), [], "WR4-1290")


def test_answer_without_the_order_line_fails():
    assert "part number" in failed("Try the sensor.", [])
