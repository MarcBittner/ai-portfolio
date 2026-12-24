import pytest

from readmit_tieout.engine import Refused
from readmit_tieout.extracts import SAMPLE_REPORT, SAMPLE_SOURCE, compare

SOURCE = """CSN,PAYER,OUT_TIME,LOS
1,Medicare,2026-10-01 10:00,2
2,Medicare,2026-10-02 10:00,3
3,,2026-10-03 10:00,4
4,,2026-10-04 10:00,5
5,Aetna,2026-10-05 10:00,6
"""
REPORT = """CSN,PAYER,OUT_TIME,LOS,PROVIDER
1,Medicare,2026-10-01 15:00,2,A
1,Medicare,2026-10-01 15:00,2,B
2,Medicare,2026-10-02 15:00,3,A
5,Aetna,2026-10-05 15:00,7,C
9,Medicare,2026-10-09 15:00,1,C
"""


def test_every_row_is_accounted_for_and_patterns_are_named():
    r = compare(SOURCE, REPORT, "CSN", "LOS")
    assert (r["source_rows"], r["report_rows"]) == (5, 5)  # equal counts, different stays
    assert {g["id"]: g["keys"] for g in r["groups"]} == {
        "repeated": ["1"],
        "missing": ["3", "4"],
        "extra": ["9"],
        "different": ["1", "2", "5"],
    }
    # Report LOS 15, source 20: repeated -2, extra -1, missing +9, different -1.
    assert {g["id"]: g["effect"] for g in r["groups"]} == {"repeated": -2, "missing": 9, "extra": -1, "different": -1}
    assert (r["report_sum"], r["source_sum"]) == (15, 20)
    clues = " ".join(c for g in r["groups"] for c in g["clues"])
    assert "PROVIDER changes between the copies" in clues
    assert "PAYER is empty on all 2 missing rows and on no matched row" in clues
    assert "OUT_TIME is 5 hours later in the dashboard on all 3" in clues


def test_identical_extracts_tie():
    r = compare(SOURCE, SOURCE, "CSN", None)
    assert r["tied"] and r["groups"] == []


def test_number_format_is_not_a_difference():
    assert compare("K,V\n1,2\n", "K,V\n1,2.0\n", "K", "V")["tied"]


def test_us_date_format_is_not_a_difference():
    ours = "K,T\n1,2026-10-03 08:10\n2,2026-10-04 21:10:00\n3,2026-10-05\n"
    theirs = "K,T\n1,10/3/2026 8:10\n2,10/04/2026 9:10:00 PM\n3,10/5/2026\n"
    assert compare(ours, theirs, "K", None)["tied"]


def test_windows_file_with_tabs_and_byte_order_mark():
    assert compare("\ufeffCSN\tV\r\n1\t2\r\n", "csn,v\n1,2\n", None, None)["tied"]


@pytest.mark.parametrize(
    "source, report, key, value, says",
    [
        ("", "A\n1", None, None, "empty"),
        ("A\n1", "B\n1", None, None, "no column in common"),
        ("A,B\n1,2", "A,B\n1,2", "Z", None, "Z"),
        ("A\n1\n1", "A\n1", "A", None, "repeats"),
        ("A,B\n1,x", "A,B\n1,2", "A", "B", "number"),
        ("A,A\n1,2", "A\n1", "A", None, "twice"),
        ("A,B\n1", "A,B\n1,2", "A", None, "line 2"),
        ("A,B\n1,nan", "A,B\n1,2", "A", "B", "number"),
        ("A,B\n1,1e308\n2,1e308", "A,B\n1,2", "A", "B", "number"),
    ],
)
def test_bad_extracts_are_refused(source, report, key, value, says):
    with pytest.raises(Refused, match=says):
        compare(source, report, key, value)


def test_the_example_on_screen_shows_a_lucky_tie():
    r = compare(SAMPLE_SOURCE, SAMPLE_REPORT, None, "ED_MINUTES")
    assert r["source_rows"] == r["report_rows"] and not r["tied"]
    assert {g["id"] for g in r["groups"]} == {"repeated", "missing"}
    assert all(g["clues"] for g in r["groups"])
