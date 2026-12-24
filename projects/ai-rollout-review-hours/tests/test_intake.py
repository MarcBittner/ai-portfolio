import pytest

from rollout.intake import DataError, parse_changes, parse_reviewers

HEAD = "id,team,area,risk,author,reviewer,ai,lines,review_minutes,merged,failed\n"


def test_good_rows_in_the_shapes_spreadsheets_produce():
    rows = parse_changes("\ufeff" + HEAD.replace(",", ";").upper() + "1;T;a;High;x;y;YES;120;30;2026-02-01T09:30:00Z;no\n")
    assert rows[0].ai and rows[0].risk == "high" and rows[0].merged.isoformat() == "2026-02-01"
    assert rows[0].cycle_hours is None


def test_every_bad_line_is_named():
    bad = HEAD + "1,T,a,low,x,y,maybe,10,5,2026-02-01,no\n1,T,a,low,x,y,yes,ten,5,01/02/2026,no\n2,T,a,low,x\n"
    with pytest.raises(DataError) as e:
        parse_changes(bad)
    text = " | ".join(e.value.problems)
    assert "line 2: ai must be yes or no" in text
    assert "line 3: lines must be a whole number" in text and "line 3: merged must be a date" in text
    assert "line 4" in text


@pytest.mark.parametrize("text,words", [
    ("", "empty"), ("id,team\n1,T\n", "missing column"), (HEAD, "no rows"),
    (HEAD.replace("team", "team,team"), "team twice"),
    (HEAD + "1,T,a,low,x,y,no,1,1,2026-02-01,no\n" * 2, "appears twice"),
    (HEAD + "1,T,a,low,x,y,no,-5,1,2026-02-01,no\n", "whole number"),
    (HEAD + "1,T,a,low,x,y,no,5,nan,2026-02-01,no\n", "review_minutes")])
def test_unusable_files_say_why(text, words):
    with pytest.raises(DataError) as e:
        parse_changes(text)
    assert words in " ".join(e.value.problems)


def test_reviewers():
    r = parse_reviewers("reviewer,team,hours_per_week,areas\nP,X,4.7,a; b\n")[0]
    assert r.areas == ("a", "b") and r.hours == 4.5  # rounded down to a half hour
    with pytest.raises(DataError):
        parse_reviewers("reviewer,team,hours_per_week,areas\nP,X,-1,a\n")
    with pytest.raises(DataError):
        parse_reviewers("reviewer,team,hours_per_week,areas\nP,X,1,a\nP,Y,1,a\n")
