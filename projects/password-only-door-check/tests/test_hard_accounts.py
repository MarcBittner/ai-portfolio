"""40 accounts whose answers were written by hand before the checker existed."""
import csv
from pathlib import Path

import pytest

from doorcheck import data, rules

ROWS = list(csv.DictReader((Path(__file__).parent / "hard_accounts.csv").open()))
WORD = {"y": "yes", "n": "no", "u": "unknown"}
EXPORTS = data.load()
RUNS = {c: rules.run(EXPORTS, c) for c in rules.CHOICES}


def find(choice, key):
    accounts = RUNS[choice]["accounts"]
    local = key.split("_partner")[0]
    hits = [a for upn, a in accounts.items() if upn.split("@")[0].split("_")[0] == local]
    assert len(hits) == 1, key
    return hits[0]


def test_forty_accounts():
    assert len(ROWS) == 40


@pytest.mark.parametrize("row", ROWS, ids=[r["account"] for r in ROWS])
def test_hand_answers(row):
    for choice in rules.CHOICES:
        got = find(choice, row["account"])
        want = (WORD[row[f"{choice}_stranger"]], WORD[row[f"{choice}_user"]])
        assert (got["stranger"], got["user"]) == want, f"{choice}: {row['why']}"
