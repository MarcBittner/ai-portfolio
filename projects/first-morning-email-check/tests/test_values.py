import pytest

from firstmail import files
from firstmail.values import read_amount, read_date, site


@pytest.mark.parametrize("text,style,want", [
    ("03/04/2027", "mdy", "2027-03-04"), ("03/04/2027", "dmy", "2027-04-03"), ("25/03/2027", "mdy", None),
    ("25.03.2027", "dmy", "2027-03-25"), ("2027-03-04", "dmy", "2027-03-04"), ("30/02/2027", "dmy", None),
    ("soon", "mdy", None), ("", "mdy", None)])
def test_dates(text, style, want):
    assert read_date(text, style) == want


@pytest.mark.parametrize("text,style,want", [
    ("1.250", "point", 1.25), ("1.250", "comma", 1250), ("$12,500.00", "point", 12500), ("$12,500.00", "comma", None),
    ("4.500,50", "comma", 4500.5), ("4.500,50", "point", None), ("900", "comma", 900), ("12k", "point", None),
    ("USD 900", "point", 900), ("€1.200", "comma", None), ("9" * 400, "point", None)])
def test_amounts(text, style, want):
    assert read_amount(text, style) == want


def test_sites():
    assert site("https://www.Riverside.example/") == site("riverside.example")
    assert site("facebook.com/a") != site("facebook.com/b")
    assert site("facebook.com") is None and site("") is None


def test_crm_headers_and_faults():
    head = "Record ID,Associated Company ID,Deal Name,Amount,Deal Stage,Close Date,Create Date,Deal Owner,Next Step\n"
    assert files.read("deals", head + "1,2,Spring,5,Open,,,U1,")[0]["stage"] == "Open"
    for text, says in [("", "empty"), ("a,b\n1,2", "no column for"), (head, "no row"), (head + "1,2", "line 2: 2 values"),
                       (head + "1,2,,5,Open,,,U1,", "line 2: name is empty"),
                       (head + "1,2,S,5,O,,,U1,\n1,2,S,5,O,,,U1,", "already on line 2"), (head + '"1', "not readable")]:
        with pytest.raises(files.FileError, match=says):
            files.read("deals", text)
