import json
from pathlib import Path

import pytest

from spendplan.rules import find_breaks

DATA = json.loads((Path(__file__).parent / "rule_cases.json").read_text())
OVER = DATA["already_over"]
CASES = [(c, DATA["allotments"]) for c in DATA["cases"]] + [(c, OVER["allotments"]) for c in OVER["cases"]]


def grid(cells):
    out = [0] * (len(DATA["lines"]) * 12)
    for key, amount in cells.items():
        line, month = map(int, key.split(","))
        out[line * 12 + month] = amount
    return out


@pytest.mark.parametrize("case,allotments", CASES, ids=[c["name"] for c, _ in CASES])
def test_shared_cases(case, allotments):
    published = grid(DATA["published"])
    proposed = grid(DATA["published"] | case["set"])
    offices = [line[0] for line in DATA["lines"]]
    found = find_breaks(offices, DATA["closed"], allotments, grid(DATA["held"]), published, proposed)
    assert found == case["breaks"]
