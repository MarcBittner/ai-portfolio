import pytest

from sheetrules.formula import Unsupported, evaluate, relative, shift

CELLS = {("", "A", 1): 10, ("", "B", 1): 4, ("", "C", 1): "Export", ("", "D", 1): None,
         ("Rates", "A", 1): "Pumps", ("Rates", "B", 1): 0.3, ("Rates", "A", 2): "Valves", ("Rates", "B", 2): 0.45,
         ("My list", "A", 1): 7}


def run(text):
    return evaluate(text, lambda s, c, r: CELLS.get((s, c, r)), lambda s: 2)


@pytest.mark.parametrize(("text", "value"), [
    ("1+2*3", 7), ("(1+2)*3", 9), ("-2^2", 4), ("10%*50", 5), ("A1/B1", 2.5), ("$A$1-B$1", 6), ("D1+1", 1),
    ('C1="export"', True), ('IF(A1>=10,"yes","no")', "yes"), ('IF(D1="","blank",1)', "blank"),
    ("ROUND(2.5,0)", 3), ("ROUND(-2.5,0)", -3), ("ROUND(1.005,2)", 1.01), ("ROUNDUP(2.1,0)", 3), ("ROUND(1234,-2)", 1200),
    ("MIN(A1,B1,3)", 3), ("SUM(A1:B1)", 14), ('A1&" pcs"', "10 pcs"), ('AND(A1>1,OR(B1>9,C1="Export"))', True),
    ('VLOOKUP("valves",Rates!A:B,2,FALSE)', 0.45), ('VLOOKUP("Pumps",Rates!$A$1:$B$2,2,0)', 0.3),
    ("INDEX(Rates!B1:B2,MATCH(\"Valves\",Rates!A1:A2,0))", 0.45), ('XLOOKUP("Pumps",Rates!A1:A2,Rates!B1:B2)', 0.3),
    ("'My list'!A1*2", 14), ("IFERROR(1/0,9)", 9), ('IFERROR(VLOOKUP("x",Rates!A:B,2,FALSE),"none")', "none"),
    ("1/0", "#DIV/0!"), ('VLOOKUP("x",Rates!A:B,2,FALSE)', "#N/A"), ('"a"*2', "#VALUE!"), ("1<>2", True), ("IF(FALSE(),1,2)", 2),
])
def test_like_excel(text, value):
    assert run(text) == (pytest.approx(value) if isinstance(value, float) else value)


@pytest.mark.parametrize("text", ["OFFSET(A1,1,1)", "Table1[Price]", "1+", "IF(1", "VLOOKUP(1,A1:B1,2)", "", "(" * 1900, "1" + "+1" * 1500])
def test_what_it_cannot_read_is_said_and_not_guessed(text):
    with pytest.raises(Unsupported):
        run(text)


def test_shift_moves_only_what_excel_moves():
    assert shift("A2*$B$2+C$2+Rates!A2&\"A2\"", 3) == "A5*$B$2+C$2+Rates!A5&\"A2\""
    assert shift("LOG10(A2)", 1) == "LOG10(A3)"


def test_same_formula_on_two_rows_has_one_shape():
    assert relative("G2*H2", 2) == relative("G9*H9", 9)
    assert relative("G2*H2", 2) != relative("G2*H9", 9)
