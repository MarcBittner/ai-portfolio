"""The 60 bills: 30 used while building, 30 written by another prompt and held back."""

import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
ANSWERS = Path(__file__).parent / "data" / "answers"


def load_bills():
    bills = []
    for name, held_out in (("bills_working.json", False), ("bills_held_out.json", True)):
        for bill in json.loads((DATA / name).read_text()):
            bills.append({**bill, "held_out": held_out})
    return bills


def load_answer(bill_id):
    """The recorded model answer as text, exactly as it came."""
    return (ANSWERS / f"{bill_id}.txt").read_text()
