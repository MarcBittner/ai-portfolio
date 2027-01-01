"""The hard rules: which census is the largest, what a border change does to it, and what is missing."""
from countypeak.geo import alaska, lower48
from countypeak.partiv import parse_line
from countypeak.rules import YEARS, facts, history, peak, peak_within_borders


def row(values):
    """Counts by census, 1900 to 2020; None where the county was not counted."""
    assert len(values) == len(YEARS)
    return list(values)


def test_thirteen_censuses():
    assert YEARS == list(range(1900, 2021, 10))


def test_peak_is_the_largest_count():
    assert peak(row([5, 9, 7, 6, 5, 4, 3, 3, 2, 2, 2, 2, 2])) == 1910


def test_a_tie_takes_the_later_census():
    assert peak(row([1, 1, 1, 1, 1, 1, 1, 1, 9, 2, 9, 3, 1])) == 2000


def test_missing_counts_are_skipped():
    assert peak(row([None] * 11 + [3, 4])) == 2020
    assert peak(row([None, None, 8, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2])) == 1920


def test_renamed_county_keeps_its_history():
    old = {"46113": [100] * 10}
    counted = history("46102", old, {"46113": 120}, {"46113": 110}, 105)
    assert counted == [100] * 10 + [120, 110, 105]


def test_a_split_area_gets_no_borrowed_history():
    assert history("02063", {"02261": [1] * 10}, {"02261": 2}, {"02261": 3}, 4) == [None] * 12 + [4]


def test_border_change_counts_only_censuses_since():
    # Large before it was cut in 1920: within today's borders the largest is 1930.
    counts = row([50, 99, 20, 30, 25, 24, 23, 22, 21, 20, 19, 18, 17])
    assert peak(counts) == 1910
    assert peak_within_borders(counts, 1920) == 1930


def test_statehood_census_of_1907_starts_at_1910():
    counts = row([90, 10, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8])
    assert peak_within_borders(counts, 1907) == 1910


def test_no_border_date_gives_no_answer():
    assert peak_within_borders([1] * 13, None) is None


def test_book_lines_are_read_despite_the_scan():
    assert parse_line("Jewell ..................... 1870 1870 20089") == ("Jewell", 1870, "20089")
    assert parse_line("Columbus ................................. 1810 880 37047") == ("Columbus", 1880, "37047")
    assert parse_line("Beckham .................................. 19!)7 1907 40009") == ("Beckham", 1907, "40009")
    assert parse_line("Lunenburg ................... 1790 1790") == ("Lunenburg", 1790, None)
    assert parse_line("Foote ........................................ 1880 -20055.1") is None
    assert parse_line("County census change since code") is None


def test_facts_are_counted_from_the_counties():
    counties = [
        {"counts": row([9] + [1] * 12), "since": 1900},
        {"counts": row([1] * 12 + [9]), "since": 1900},
        {"counts": row([1, 9] + [1] * 10 + [2]), "since": 1920},
    ]
    f = facts(counties)
    assert f["counties"] == 3
    assert f["past"] == 2
    assert f["byCensus"][0] == 1 and f["byCensus"][-1] == 1
    assert f["peakedBy1950"] == 2
    assert f["peopleAtLargest"] == 9
    assert f["people"] == 12
    assert f["dated"] == 3
    assert f["peakBeforeBorderChange"] == 1
    assert f["pastWithinBorders"] == 1  # the third is largest in 2020 once only 1920 on counts


def test_the_projection_matches_the_shapes_it_is_added_to():
    # The middle of Kansas in us-atlas's drawing units, and Anchorage in its Alaska panel.
    x, y = lower48(-98.2, 39.8)
    assert 455 < x < 500 and 255 < y < 300
    x, y = alaska(-149.9, 61.2)
    assert 80 < x < 200 and 450 < y < 580
