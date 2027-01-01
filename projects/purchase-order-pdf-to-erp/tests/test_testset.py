import json
import shutil
from pathlib import Path

from poerp.testset import cases, measure

PUBLISHED = Path(__file__).parents[1] / "src" / "poerp" / "testset_results.json"


def test_the_set_is_large_varied_and_has_each_defect():
    made = cases()
    assert len(made) >= 60
    assert {c["order"]["layout"] for c in made} == {"A", "B", "C", "E", "F"}
    assert any(c["order"].get("scanned") for c in made)
    assert any(len(c["order"]["lines"]) > c["order"].get("rows_per_page", 30) for c in made)


def test_text_pdfs_lose_no_planted_defect_and_hold_no_clean_line():
    result = measure([c for c in cases() if not c["order"].get("scanned")])
    assert all(k["caught"] == k["planted"] > 0 for k in result["kinds"]), result["kinds"]
    assert result["held_without_need"] == 0
    assert result["values_right"] == result["values"]


def test_the_numbers_on_the_page_are_the_ones_the_code_gives():
    published = json.loads(PUBLISHED.read_text())
    assert published["pdfs"] == len(cases())
    if shutil.which("tesseract"):
        assert measure(cases()) == published
