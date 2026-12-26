import pytest

from reviewhours.sample import SAMPLE
from reviewhours.tables import COLUMNS, read


def test_the_sample_reads():
    d, faults = read(SAMPLE)
    assert faults == []
    assert len(d.areas) == 7 and d.changes and d.reviews and d.people


def test_tabs_from_a_spreadsheet_read_too():
    d, faults = read({**SAMPLE, "people": SAMPLE["people"].replace(",", "\t")})
    assert not faults and d.people == read(SAMPLE)[0].people


@pytest.mark.parametrize("table,change,said", [
    ("people", lambda t: t.replace("hours", "time", 1), "column hours is missing"),
    ("people", lambda t: t + "\nX,Web audio,lots", "hours must be a number"),
    ("people", lambda t: t + "\nX,Web audio,-3", "hours must be"),
    ("people", lambda t: t + "\nX,Web audio,nan", "hours must be"),
    ("people", lambda t: t + "\nX,Drums,3", "Drums is not in the areas table"),
    ("areas", lambda t: t + "\nWeb audio,3,no", "is there twice"),
    ("areas", lambda t: t + "\nDrums,3,perhaps", "yes or no"),
    ("changes", lambda t: t + "\nQ,Title,Drums,A,pass,30,,no", "Drums is not in the areas table"),
    ("changes", lambda t: t + "\nQ,Title,Web audio,A,maybe,30,,no", "pass or flag"),
    ("changes", lambda t: t + "\nQ,Title,Web audio,A,pass,0,,no", "minutes must be"),
    ("reviews", lambda t: t + "\nR,Web audio,4,pass,approve,10,60,yesterday,no", "a date like 2027-01-11"),
    ("reviews", lambda t: "", "is empty"),
    ("tests", lambda t: "version,area,caught,missed,false_alarms\n5,Web audio,1.5,0,0", "whole number"),
])
def test_a_fault_names_its_table_and_line(table, change, said):
    text = change(SAMPLE[table].rstrip("\n"))
    _, faults = read({**SAMPLE, table: text})
    assert faults and faults[0]["table"] == table and said in faults[0]["text"], faults
    if text.count("\n") > 1 and "column" not in said:
        assert faults[0]["line"] == text.count("\n") + 1


def test_limits():
    row = "\nQ{},Title,Web audio,A,pass,30,,no"
    _, faults = read({**SAMPLE, "changes": SAMPLE["changes"].split("\n")[0] + "".join(row.format(i) for i in range(81))})
    assert "80" in faults[0]["text"]
    assert set(COLUMNS) == set(SAMPLE)
