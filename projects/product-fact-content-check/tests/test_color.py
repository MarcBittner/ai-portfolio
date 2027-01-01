from pathlib import Path

import pytest

from factcheck.color import ciede2000

PAIRS = [[float(v) for v in line.split()] for line in
         (Path(__file__).parent / "ciede2000_pairs.txt").read_text().splitlines()]


def test_all_34_published_pairs_are_there():
    assert len(PAIRS) == 34


@pytest.mark.parametrize("row", PAIRS)
def test_published_pair(row):
    assert ciede2000(row[:3], row[3:6]) == pytest.approx(row[6], abs=1e-4)
    assert ciede2000(row[3:6], row[:3]) == pytest.approx(row[6], abs=1e-4)
