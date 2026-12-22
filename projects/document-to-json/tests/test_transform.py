from decimal import Decimal

import pytest

from document_to_json.fields import to_date
from document_to_json.samples import SAMPLES
from document_to_json.transform import transform
from document_to_json.words import amount_in_words


@pytest.mark.parametrize(
    ("name", "kind", "status"),
    [
        ("Receipt", "receipt", "ok"),
        ("Invoice", "invoice", "ok"),
        ("Purchase order", "purchase_order", "ok"),
        ("Check (words disagree)", "check", "needs_review"),
        ("W-2 (box 4 wrong)", "w2", "needs_review"),
    ],
)
def test_every_sample(name, kind, status):
    result = transform(SAMPLES[name])
    assert (result["type"], result["status"]) == (kind, status), result["reasons"]


def test_planted_mistakes_are_named():
    assert transform(SAMPLES["Check (words disagree)"])["reasons"] == [
        "words match figures: expected 249.84, document says 294.84"
    ]
    assert transform(SAMPLES["W-2 (box 4 wrong)"])["reasons"] == [
        "box 4 is 6.2% of box 3: expected 2988.40, document says 2898.40"
    ]


def test_wrong_total_is_not_accepted():
    result = transform(SAMPLES["Receipt"].replace("Total: $61.30", "Total: $16.30"))
    assert result["status"] == "needs_review"
    assert result["data"]["total"] == "16.30"


def test_two_totals_are_not_guessed():
    result = transform(SAMPLES["Receipt"] + "Total: $99.00\n")
    assert result["data"]["total"] is None
    assert any("2 different values" in reason for reason in result["reasons"])


def test_missing_field_is_reported():
    result = transform(SAMPLES["Invoice"].replace("Due date: December 2, 2026\n", ""))
    assert "due_date: not found" in result["reasons"]


def test_unknown_and_mixed_types_are_rejected():
    assert transform("hello")["status"] == "rejected"
    assert transform(SAMPLES["Receipt"] + "INVOICE\n")["status"] == "rejected"


def test_ambiguous_date():
    assert to_date("03/04/2026") is None
    assert to_date("11/18/2026").isoformat() == "2026-11-18"


def test_amount_in_words():
    assert amount_in_words("One thousand two hundred and 5/100 dollars") == Decimal("1200.05")
    assert amount_in_words("Twelve blorps") is None
