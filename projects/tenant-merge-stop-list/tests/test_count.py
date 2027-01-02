from pathlib import Path

from tenantstops.count import count
from tenantstops.testfirms import WORKING


def test_the_working_companies_miss_only_the_quarterly_job():
    out = count(WORKING)
    assert out["companies"] == 22
    assert out["named_for_nothing"] == 0
    assert out["missed"] == out["missed_quarterly"] == 1


def test_the_list_is_written_without_the_finder():
    source = Path(__file__).parents[1] / "src/tenantstops/testfirms.py"
    assert "finder" not in source.read_text().split('"""', 2)[2]
