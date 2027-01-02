"""The right dates of the 40 bundles were written by hand; the second counter checks each one that is counted."""

import json
from datetime import date
from pathlib import Path

import pytest
from second_counter import walk

BUNDLES = sorted((Path(__file__).parents[1] / "src/duedates/data/bundles").glob("*.json"))


def test_there_are_28_to_work_with_and_12_put_away():
    sets = [json.loads(p.read_text())["set"] for p in BUNDLES]
    assert (sets.count("work"), sets.count("held")) == (28, 12)


@pytest.mark.parametrize("path", BUNDLES, ids=lambda p: p.stem)
def test_hand_written_dates_agree_with_the_second_counter(path):
    for answer in json.loads(path.read_text())["answers"]:
        assert answer["because"]
        if "count" in answer:
            c = answer["count"]
            got = walk(date.fromisoformat(c["from"]), c["days"], c["forward"], c["mail"], c["court"])
            assert got.isoformat() == answer["day"], answer
