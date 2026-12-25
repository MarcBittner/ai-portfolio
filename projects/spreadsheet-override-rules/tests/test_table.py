"""A sheet small enough to check by eye: Total = Qty * Price each, with habits built in by hand."""
import io
import random
import zipfile

import pytest

from sheetrules import xlsx
from sheetrules.main import SAMPLE
from sheetrules.mine import measure, place, round_between, suggest, words
from sheetrules.table import Rule, Table


def sheet(rows, formulas, head, name="Orders", other=()):
    s = xlsx.Sheet(name)
    for i, h in enumerate(head):
        s.values[chr(65 + i), 1] = h
    for r, row in enumerate(rows, 2):
        for i, v in enumerate(row):
            c = chr(65 + i)
            if v is not None:
                s.values[c, r] = v
            if c in formulas and (c, r) not in formulas.get("typed", ()):
                s.formulas[c, r] = formulas[c].replace("#", str(r))
    return [s, *other]


def orders():
    """12 rows; West pays 10% more (rows 3, 6, 9), Acme always pays 100 flat (rows 4, 9 and 12)."""
    rows, typed = [], set()
    for r in range(2, 14):
        region = "West" if r in (3, 6, 9) else "East"
        who = "Acme" if r in (4, 9, 12) else "Bolt" if r % 2 else "Cog"
        qty, each = r * 10, 5
        total = qty * each
        if who == "Acme":
            total = 100
        elif region == "West":
            total = total * 11 // 10
        if total != qty * each:
            typed.add(("E", r))
        rows.append([region, who, qty, each, total])
    return Table(sheet(rows, {"E": "C#*D#", "typed": typed}, ["Region", "Customer", "Qty", "Each", "Total"]))


WEST = Rule("Total", (("Region", "is", "West"),), "times", 1.1)
ACME = Rule("Total", (("Customer", "is", "Acme"),), "set", 100)


def test_typed_over_cells_and_what_the_formula_would_say():
    t = orders()
    assert {(o["row"], o["typed"], o["formula"]) for o in t.overrides()} == {
        (3, 165, 150), (4, 100, 200), (6, 330, 300), (9, 100, 450), (12, 100, 600)}
    assert t.proof == 7 and t.replay([])["right"] == 7


def test_a_typed_cell_that_equals_the_formula_is_no_override():
    t = Table(sheet([[1, 2], [2, 4], [3, 6], [4, 8]], {"B": "A#*2", "typed": {("B", 4)}}, ["In", "Out"]))
    assert t.overrides() == []


def test_replay_counts_by_hand():
    t = orders()
    assert t.replay([WEST])["right"] == 9  # rows 3 and 6 are settled; row 9 is West but Acme's price won
    assert t.replay([WEST, ACME])["right"] == 11
    assert t.replay([ACME, WEST])["right"] == 12
    assert t.replay([ACME, WEST])["both"] == [9]


def test_a_new_rule_goes_where_the_history_wants_it():
    t = orders()
    assert place(t, [WEST], ACME)["rules"] == [ACME, WEST]
    assert place(t, [ACME], WEST)["rules"] == [ACME, WEST]


def test_the_search_finds_the_habit_and_reports_what_speaks_against_it():
    t = orders()
    top = suggest(t, [])[0]
    assert top["rule"] == ACME and top["fixes"] == [4, 9, 12]
    m = measure(t, [], WEST)
    assert (m["fixes"], m["breaks"], m["against"]) == ([3, 6], [], [9])


def test_random_typing_on_a_large_sheet_gives_no_long_list_of_false_rules():
    rng = random.Random(4)
    rows, typed = [], set()
    for r in range(2, 602):
        qty, each = rng.randint(1, 500), rng.randint(1, 90)
        odd = rng.random() < 0.3
        if odd:
            typed.add(("E", r))
        rows.append([f"r{rng.randrange(20)}", f"c{rng.randrange(30)}", qty, each,
                     qty * each * (rng.choice([0.8, 0.9, 1.1, 1.2, 1.3]) if odd else 1)])
    t = Table(sheet(rows, {"E": "C#*D#", "typed": typed}, ["Region", "Customer", "Qty", "Each", "Total"]))
    assert len(suggest(t, [])) <= 1


def test_rules_in_words():
    assert words(WEST) == "When Region is West, Total is 10% higher than the formula"
    assert words(ACME) == "When Customer is Acme, Total is 100"
    assert words(Rule("Total", (("Qty", "from", 1500),), "plus", -20)) == \
        "When Qty is at least 1,500, Total is 20 lower than the formula"


@pytest.mark.parametrize(("low", "high", "limit"), [(46810, 52740, 50000), (0.231, 0.248, 0.24), (9, 12, 10), (3, 4, 4),
                                                    (99, 101, 100), (-5, 3, 1), (-12, -9, -10)])
def test_limit_is_the_roundest_number_in_the_gap(low, high, limit):
    got = round_between(low, high)
    assert low < got <= high
    if low != -5:
        assert got == pytest.approx(limit)


@pytest.mark.parametrize("rule", [
    Rule("Qty", (("Region", "is", "West"),), "set", 1), Rule("Total", (("Total", "from", 5),), "set", 1),
    Rule("Total", (), "set", 1), Rule("Total", (("Nope", "is", 1),), "set", 1),
    Rule("Total", (("Qty", "from", "many"),), "set", 1), Rule("Total", (("Qty", "is", 1),), "times", "x"),
    Rule("Total", (("Qty", "is", 1),), "explode", 1),
])
def test_rules_that_make_no_sense_are_refused(rule):
    with pytest.raises(ValueError, match=r".+"):
        orders().check_rules([rule])


def test_the_app_runs_formulas_and_the_first_rule_that_fits():
    t = orders()
    row = {"Region": "West", "Customer": "Acme", "Qty": 7, "Each": 5}
    made, trace = t.run(row.get, [ACME, WEST], 14)
    assert made == {"Total": 100}
    assert trace[0] == {"column": "Total", "formula": 35, "value": 100, "rule": 0, "also": [1]}


def test_a_formula_it_cannot_read_is_named_and_left_out():
    rows = [[i, i * 2, i * 3] for i in range(1, 7)]
    t = Table(sheet(rows, {"B": "A#*2", "C": "OFFSET(A#,0,0)*3"}, ["In", "Two", "Three"]))
    assert list(t.model) == ["Two"] and "OFFSET" in t.unread["Three"]


def test_a_column_that_comes_out_differently_is_not_trusted():
    rows = [[i, i * 2, i * 3 + (i == 2)] for i in range(1, 7)]
    t = Table(sheet(rows, {"B": "A#*2", "C": "A#*3"}, ["In", "Two", "Three"]))
    assert "1 of 6" in t.unread["Three"]


@pytest.mark.parametrize(("sheets", "says"), [
    (sheet([[1, 2]] * 4, {}, ["A", "B"]), "no formulas"), (sheet([[1, 2]] * 4, {"B": "A#*2"}, ["A", "A"]), "Two columns"),
    ([xlsx.Sheet("E")], "empty"),
])
def test_sheets_without_a_table_get_a_reason(sheets, says):
    with pytest.raises(ValueError, match=says):
        Table(sheets)


def workbook(cells, extra=""):
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
                   'relationships"><sheets><sheet name="S" r:id="a"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<R><Relationship Id="a" Target="worksheets/sheet1.xml"/></R>')
        z.writestr("xl/worksheets/sheet1.xml", f"{extra}<worksheet {ns}><sheetData><row>{cells}</row></sheetData></worksheet>")
    return out.getvalue()


def test_shared_formulas_are_copied_down_like_excel_does():
    s = xlsx.read(workbook('<c r="B2"><f t="shared" si="0" ref="B2:B4">A2*$C$1</f><v>4</v></c>'
                           '<c r="B3"><f t="shared" si="0"/><v>6</v></c>'))[0]
    assert s.formulas == {("B", 2): "A2*$C$1", ("B", 3): "A3*$C$1"} and s.values["B", 3] == 6


@pytest.mark.parametrize("data", [b"", b"not a zip", workbook('<c r="B2"><v>x</v></c>'), workbook('<c r="B2" t="s"><v>x</v></c>'), workbook("<c><v>1</v></c>"),
                                  workbook("", '<!DOCTYPE x [<!ENTITY a "b">]>'), workbook("<broken")])
def test_broken_files_are_refused_in_plain_words(data):
    with pytest.raises(ValueError, match=r"workbook"):
        xlsx.read(data)


def filled(formula, value):
    head = '<c r="A1" t="inlineStr"><is><t>In</t></is></c><c r="B1" t="inlineStr"><is><t>Out</t></is></c>'
    return workbook(head + "".join(f'<c r="A{r}"><v>{r}</v></c><c r="B{r}"><f>{formula.replace("#", str(r))}</f><v>{value}</v></c>'
                                   for r in range(2, 8)))


def test_a_workbook_never_calculated_says_what_to_do():
    with pytest.raises(ValueError, match="no saved results"):
        Table(xlsx.read(filled("A#*2", "")))


def test_a_sheet_with_no_readable_column_is_not_called_clean():
    with pytest.raises(ValueError, match="Out.*OFFSET"):
        Table(xlsx.read(filled("OFFSET(A#,0,0)", 1)))


@pytest.mark.parametrize("formula", ["ROUND(A#,400)", "ROUND(A#*1E300,5)", "LEFT(A#,1E400)", "INDEX($A$1:$B$3,1E308*10)", "2^A#^A#^9",
                                     "ROUND(A#,-999999999)", "SUM($A$1:$XFD$9000)", "SUM($A$1:$A$99999999)"])
def test_extreme_formulas_do_not_break_the_reader(formula):
    try:
        Table(xlsx.read(filled(formula, 1)))
    except ValueError as e:
        assert "Out" in str(e)


def test_the_sample_workbook_has_the_styles_a_strict_reader_asks_for():
    """Excel offers to repair a workbook whose fills, fonts or borders are empty."""
    styles = zipfile.ZipFile(SAMPLE).read("xl/styles.xml").decode()
    assert styles.count("<patternFill") == 2 and styles.count("<sz ") == 2 and "<left/>" in styles and "<cellStyles" in styles
