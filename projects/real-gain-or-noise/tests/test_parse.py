import pytest

from gaincheck.parse import BadInput, read_cases, read_runs

HEAD = "approach,case,run,group,outcome,cost,seconds,trace\n"


@pytest.mark.parametrize("text,says", [
    ("", "empty"),
    ("a,b\n1,2\n", "approach"),
    (HEAD, "no runs"),
    (HEAD + "x,c1,1,g,maybe,0,1,\n", "line 2"),
    (HEAD + "x,c1,1,g,right,much,1,\n", "line 2"),
    (HEAD + "x,c1,1,g,right,nan,1,\n", "line 2"),
    (HEAD + "x,c1,1,g,right,0,-4,\n", "line 2"),
    (HEAD + "x,c1,1,g,right,0,1,\nx,c1,1,g,wrong,0,1,\n", "line 3"),
    (HEAD + "x,c1,1,g,right,0,1,\nx,c1,2,h,wrong,0,1,\n", "line 3"),
    (HEAD + ",c1,1,g,right,0,1,\n", "line 2"),
    (HEAD + "".join(f"a{i},c1,1,g,right,0,1,\n" for i in range(9)), "8 approaches"),
])
def test_bad_runs_name_the_line_and_the_fault(text, says):
    with pytest.raises(BadInput, match=says):
        read_runs(text)


def test_optional_columns_and_spreadsheet_exports():
    r = read_runs("\ufeffApproach;Case;Outcome;Cost\r\nx;c1;Right;0,02\r\n")
    assert (r[0].outcome, r[0].cost, r[0].group, r[0].run, r[0].seconds) == ("right", .02, "c1", "1", None)


def test_case_file_needs_a_known_use():
    with pytest.raises(BadInput, match="line 2"):
        read_cases("case,used_for,text\nc1,maybe,hello\n")
    assert read_cases("") == []
