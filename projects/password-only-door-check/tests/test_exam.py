"""30 made-up companies answered by a second program that never saw the checker (tests/exam/sim.py)."""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))
from exam import compare  # noqa: E402


def test_no_difference_from_the_second_program():
    with gzip.open(Path(__file__).parent / "exam" / "companies.json.gz", "rt") as handle:
        companies = json.load(handle)
    total, faults, examples = compare(companies)
    assert len(companies) == 30 and total == 11034
    assert dict(faults) == {"closed_but_open": 0, "fine_but_stopped": 0, "unknown_but_knowable": 0, "other": 0}, \
        examples[:5]
