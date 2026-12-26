import pytest

from noticing.checks import Wrong
from noticing.own import review

# Three offices: North 10+20+30 = 60, South 5+5 = 10, East 40+40 = 80. In total 150.
CSV = """case_no,office,zip,amount,paid
c1,North,01234,10,2027-01-02
c2,North,01235,20,2027-01-03
c3,North,01236,30,2027-01-03
c4,South,01237,5,2027-01-01
c5,South,01238,5,2027-01-02
c6,East,01239,40,2027-01-03
c7,East,01240,40,2027-01-04
"""
TESTS = "models: [{name: my_table, columns: [{name: case_no, tests: [not_null, unique]}, {name: amount, tests: [not_null]}]}]"


def by_id(r):
    return {f["id"]: f for f in r["faults"]}


def test_the_figures_can_be_worked_out_by_hand():
    r = review(CSV, TESTS, "amount", "office", 1)
    f = by_id(r)
    assert (f["twice"]["right"], f["twice"]["wrong"], f["twice"]["state"]) == (150, 230, "caught")  # East again, and case numbers repeat
    assert (f["absent"]["wrong"], f["absent"]["state"]) == (90, "missed")  # without North
    assert (f["cents"]["wrong"], f["cents"]["state"]) == (90 + 6000, "missed")
    assert (f["empty"]["wrong"], f["empty"]["state"]) == (70, "caught")
    assert (f["sign"]["wrong"], f["sign"]["state"]) == (70 - 80, "missed")
    assert f["zeros"]["state"] == "harmless"  # the zip code does not enter the figure


def test_the_offered_file_notices_more():
    r = review(CSV, TESTS, None, None, 1)
    assert (r["figure"], r["group"]) == ("amount", "office")
    again = review(CSV, r["yaml"], None, None, 1)
    assert again["tests"] == 3 + len(r["add"])
    assert again["reach"] == sum(f["silent"] for f in r["faults"]) < r["reach"]


def test_odd_names_and_values_stay_data():
    text = 'id;"county""; drop table x; --";n\n' + "\n".join(f"{i};O'Brien {i % 2} {{t}};{i}" for i in range(1, 9))
    r = review(text, "", None, None, 1)
    assert r["group"] == "county_drop_table_x"
    assert by_id(r)["twice"]["wrong"] > by_id(r)["twice"]["right"]


@pytest.mark.parametrize(("text", "said"), [
    ("", "header line"), ("a,b\n1,2", "at least 5"), ("a,a\n" + "1,2\n" * 6, "name of its own"), ("a,b\n" + "1,2\n" * 5 + "1,2,3", "Row 7 has 3"),
    ("a\n" + "1\n" * 6, "2 to 30 columns"), ("a,b\n" + "1,2\n" * 6000, "5,000 rows"), ("a,b\n" + "1,2\n" * 9, "splits the rows"), ("x" * 500_000, "larger"),
])
def test_a_table_that_cannot_be_used_says_why(text, said):
    with pytest.raises(Wrong, match=said):
        review(text, "", None, None, 1)


def test_choices_are_checked():
    for figure, group, said in [("office", "case_no", "numbers"), ("amount", "nope", "in the table"), ("amount", "amount", "different")]:
        with pytest.raises(Wrong, match=said):
            review(CSV, "", figure, group, 1)
