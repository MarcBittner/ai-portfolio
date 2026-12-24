from datetime import date

import pytest

from signoff.reader import by_rules, checked, day, missing, number, po_key, stands_in, values


@pytest.mark.parametrize(("raw", "value"), [
    ("1,250.00", 1250), ("1.250,00", 1250), ("1.250", 1250), ("12.5", 12.5), ("83,47", 83.47), ("1,234,567.80", 1234567.8),
    ("twenty-five", 25), ("two hundred and forty", 240), ("about ten", None), ("", None), ("$1,000", 1000)])
def test_numbers(raw, value):
    assert number(raw) == value


def test_a_slash_date_depends_on_the_currency_unless_it_can_only_be_one():
    assert day("03/04/2026", "USD") == date(2026, 3, 4)
    assert day("03/04/2026", "GBP") == date(2026, 4, 3)
    assert day("25/04/2026", "USD") is None or day("25/04/2026", "USD") == date(2026, 4, 25)
    assert day("03.04.2026", "USD") == date(2026, 4, 3)
    assert day("1st of August 2026", None) == date(2026, 8, 1)
    assert day("31/02/2026", "GBP") is None


ORDER = """PURCHASE ORDER
PO Number: 4500-88121
Buyer: Harrowgate Foods Ltd
Tax ID: GB 123456789
Quote ref: Q-20417 rev 2

Item | Qty | Unit price | Amount
TLS-OV  TLS certificate, organisation validated | 1.200 | 189,50 | 227.400,00
Total EUR 227.400,00

Start date: 01.09.2026
Payment terms: Net 45
"""


def test_rules_read_a_table():
    kept, refused = checked(by_rules(ORDER), ORDER)
    v = values(kept)
    assert refused == [] and missing(v) == []
    assert v["quote"] == "Q-20417" and v["rev"] == 2 and v["buyer"] == "Harrowgate Foods Ltd" and v["terms"] == 45
    assert v["lines"] == [{"sku": "TLS-OV", "qty": 1200, "price": 189.5}] and v["total"] == 227400 and v["start"] == "2026-09-01"


LETTER = "We take twenty-five code signing seats for 410.00 apiece, so 10,250.00 dollars. Quote Q-1000."


def test_a_model_value_counts_only_when_it_stands_in_the_order():
    said = {"quote": "Q-1000", "total": "10,250.00", "terms": "30 days", "currency": "dollars",
            "lines": [{"sku": "CODE-SIGN", "item": "code signing seats", "qty": "twenty-five", "price": "410.00"},
                      {"sku": "CODE-SIGN", "item": "code signing seats", "qty": "25", "price": "410.00"},
                      {"sku": "TLS-OV", "item": "code signing seats", "qty": "twenty-five", "price": "410.00"}]}
    kept, refused = checked(said, LETTER)
    assert values(kept)["lines"] == [{"sku": "CODE-SIGN", "qty": 25, "price": 410}]
    assert "terms" not in kept and len(refused) == 3


@pytest.mark.parametrize("said", [{"lines": "none"}, {"lines": [None, 3, {}]}, {"po_number": ["x"]}, {"total": {"a": 1}}, {"quote": True}, {}])
def test_a_reading_of_the_wrong_shape_is_refused_not_a_crash(said):
    assert checked(said, LETTER)[0]["lines"] == []


def test_part_of_a_number_is_not_that_number():
    assert not stands_in("250", LETTER)
    assert not stands_in("10", "4100 and 104")
    assert stands_in("$", "at $5")


def test_order_numbers_that_mean_the_same():
    assert po_key("4500-88121") == po_key("4500 88121 Rev 1") == po_key("4500-88121 (copy)")
    assert po_key("4500-88121") != po_key("4500-88122")


def test_a_minus_or_half_of_a_number_word_is_not_dropped():
    assert not stands_in("8", "-8 x TLS-OV") and not stands_in("8", "price -$8")
    assert not stands_in("five", LETTER) and not stands_in("twenty", LETTER) and stands_in("twenty-five", LETTER)
    assert number("9" * 400) is None
