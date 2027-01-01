"""The counter judges filed forms against the answer list, and never asks the checker."""
import json
import pathlib

from helpers import DATA

from dispute_form import batch, count

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "dispute_form"


def test_the_counter_does_not_import_the_checker():
    source = (SRC / "count.py").read_text()
    assert "pipeline" not in source and "checker" not in source and "dates" not in source


def test_a_wrong_form_and_a_leaked_number_are_counted():
    case = {"id": "d1", "kind": "k", "private": ["0042 7313"], "harmless": ["$5.00"],
            "charges": [{"id": "c1", "name": "A", "date": "2026-12-29", "amount": "5.00"}],
            "expect": {"way": "alone", "opened": True, "charge": "c1", "problem": "not_recognized", "card": "has",
                       "ask": None, "due": "2027-01-15"}}
    form = {"Merchant": "B", "Transaction date": "December 29", "Amount": "$5.00", "Reason": "Does not recognize it",
            "Card status": "Has the card", "Answer due": "2027-01-15"}
    result = count.count([{"id": "d1", "way": "alone", "ask": None, "seen_by_ai": "0042 7313", "form": form}], [case])
    assert result["alone"] == 1 and result["alone_wrong"] == 1
    assert result["leaked"] == 1 and result["hidden_harmless"] == 1


def test_every_message_has_a_recorded_answer_for_the_text_the_ai_would_see():
    records = batch.run_all()
    assert len(records) == 120


def test_every_miss_has_a_note_and_no_note_is_stale():
    wrong = set()
    for group in batch.results()["groups"]:
        wrong |= {w["id"] for w in group["wrong"]}
    assert set(json.loads((DATA / "misses.json").read_text())) == wrong
