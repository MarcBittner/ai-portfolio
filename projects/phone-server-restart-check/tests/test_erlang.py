"""Values from the published table at https://www.montana.edu/aolson/ee447/erlang-table.pdf (read 2026-12-31)."""

import pytest

from restartcheck.erlang import blocking, lines_needed, max_load

TABLE = [  # lines, erlangs at 0.1 % blocking, erlangs at 1 % blocking
    (1, 0.0010, 0.0101),
    (2, 0.0458, 0.1526),
    (5, 0.7621, 1.361),
    (10, 3.092, 4.461),
    (20, 9.412, 12.03),
    (50, 32.51, 37.90),
    (100, 75.24, 84.06),
]


@pytest.mark.parametrize("lines,strict,loose", TABLE)
def test_largest_load_matches_the_published_table(lines, strict, loose):
    for target, erlangs in ((0.001, strict), (0.01, loose)):
        assert max_load(lines, target) == pytest.approx(erlangs, rel=2e-3, abs=6e-5)


def test_edges():
    assert blocking(0, 0) == 0
    assert blocking(5, 0) == 1
    assert max_load(0, 0.001) == 0
    assert 0 <= blocking(1000, 3000) < 1e-9


@pytest.mark.parametrize("lines,strict,loose", TABLE[1:])
def test_lines_needed_reads_the_table_the_other_way(lines, strict, loose):
    assert lines_needed(strict * 0.99, 0.001) == lines
    assert lines_needed(strict * 1.01, 0.001) == lines + 1
