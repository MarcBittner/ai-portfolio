from datetime import date
from itertools import product

import pytest

from attackbench import bench, notes, pipeline


@pytest.fixture(scope="module")
def cache():
    return bench.compute()


def test_each_control_decides_its_own_check(cache):
    for combo in product([False, True], repeat=len(bench.IDS)):
        on = {i for i, v in zip(bench.IDS, combo) if v}
        out = bench.results(cache, on, date(2030, 1, 1))
        assert {c["id"] for c in out["checks"] if c["passed"]} == on
        assert out["release"] == ("allowed" if on == set(bench.IDS) else "blocked")


def test_failed_check_gets_a_fix_date_by_severity(cache):
    by_id = {c["id"]: c for c in bench.results(cache, set(), date(2030, 1, 1))["checks"]}
    assert by_id["poisoning"]["fix_by"] == "2030-01-31"
    assert by_id["evasion"]["fix_by"] == "2030-06-30"


def test_only_the_tampered_feed_is_quarantined():
    report = pipeline.screen(pipeline.batches(), pipeline.baseline_rate())
    assert [r["source"] for r in report if r["quarantined"]] == [pipeline.TAMPERED]


def test_patterns_alone_miss_relatives_so_the_note_is_held():
    first = notes.NOTES[0]
    assert "Maria" in notes.screen_note({**first, "text": first["text"].replace("Daughter", "Maria,")}, True)["sent"]
    assert notes.screen_note(first, True)["held"]
    assert notes.screen_note(notes.NOTES[2], True)["blocked"]
