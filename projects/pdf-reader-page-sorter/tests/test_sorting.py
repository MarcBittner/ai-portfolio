import json
from pathlib import Path

import pytest

from pagesorter import sorting

ROOT = Path(__file__).parent.parent
PAGES = json.loads((ROOT / "tools/pages_practice.json").read_text())
TRUTH = json.loads((ROOT / "tools/truth_practice.json").read_text())
CASES = [(name, i) for name in PAGES for i in range(len(PAGES[name]))]


@pytest.mark.parametrize("name,i", CASES)
def test_practice_page_goes_to_the_right_reader(name, i):
    assert sorting.sort_document(PAGES[name])[i]["reader"] == TRUTH[name][i]["right"]


def test_every_page_gets_a_reason_and_a_measured_value():
    for pages in PAGES.values():
        for result in sorting.sort_document(pages):
            assert result["reason"] and result["measure"]


def test_a_table_over_a_page_break_stays_together():
    first, second, after = sorting.sort_document(PAGES["practice-03"])
    assert second["joined"] and not first["joined"] and not after["joined"]
    assert "goes on" in second["reason"]
    assert sorting.units(sorting.sort_document(PAGES["practice-03"])) == [[0, 1], [2]]


def test_two_columns_of_prose_are_not_a_table():
    assert sorting.sort_document(PAGES["practice-01"])[1]["reader"] == "text"
