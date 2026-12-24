import io
from pathlib import Path

import formulas
import pytest
from openpyxl import load_workbook

from polereview import workbook
from polereview.workspace import Workspace

DATA = Path(__file__).parents[1] / "data"
RATE = "'[review.xlsx]ASSUMPTIONS'!B2"


def cell(solution, ref):
    return solution[f"'[review.xlsx]VALUE REVIEW'!{ref}"].value[0, 0]


def same(solution, w):
    s = w.summary()
    for row, step in enumerate(("agreed", "proven", "used", "booked"), start=2):
        v = s["values"][step]
        assert cell(solution, f"B{row}") == v["poles"], step
        assert cell(solution, f"C{row}") == pytest.approx(v["dollars"], abs=0.011), step
        assert cell(solution, f"D{row}") == pytest.approx(v["value"], abs=0.011), step
    for row, step in enumerate(s["steps"][:3], start=10):
        assert cell(solution, f"B{row}") == step["poles"]
        assert cell(solution, f"C{row}") == pytest.approx(step["dollars"], abs=0.011)
    assert cell(solution, "B8") == s["spent_anyway"]["poles"]
    row = 16
    for q in w.quarters():
        for step in ("agreed", "proven", "used", "booked"):
            assert cell(solution, f"C{row}") == q["signed"][step]["value"]
            assert cell(solution, f"D{row}") == pytest.approx(q["restated"][step]["value"], abs=0.011), (row, step)
            row += 1


@pytest.fixture(scope="module")
def recalculated(tmp_path_factory):
    w = Workspace.sample(DATA)
    w.stop_orders("Hill")
    w.load_late(w.late_text())
    path = tmp_path_factory.mktemp("book") / "review.xlsx"
    path.write_bytes(workbook.build(w))
    model = formulas.ExcelModel().loads(str(path)).finish()
    return w, path, model, model.calculate()


def test_recalculated_workbook_equals_the_page(recalculated):
    w, _, _, solution = recalculated
    same(solution, w)


def test_the_file_shows_its_numbers_before_anyone_recalculates_it(recalculated):
    """Protected View and phone previews show the stored result of a formula, or an empty cell."""
    _, path, _, solution = recalculated
    formula, stored = load_workbook(path), load_workbook(path, data_only=True)
    checked = 0
    for sheet in formula:
        for row in sheet.iter_rows():
            for c in row:
                if c.data_type == "f":
                    value = solution[f"'[review.xlsx]{sheet.title.upper()}'!{c.coordinate}"].value[0, 0]
                    kept = stored[sheet.title][c.coordinate].value
                    assert kept == (value if isinstance(value, str) else pytest.approx(value, abs=0.011)), \
                        (sheet.title, c.coordinate)
                    checked += 1
    assert checked > 10_000


def test_recalculated_workbook_equals_the_page_after_a_new_rate(recalculated):
    w, _, model, _ = recalculated
    w.set_assumptions({"discount_rate": 0.09})
    same(model.calculate(inputs={RATE: 0.09}), w)


def test_totals_are_formulas_and_customer_text_is_not():
    w = Workspace.sample(DATA)
    w.db.execute("UPDATE orders SET planner = '=1+1' WHERE order_id = "
                 "(SELECT order_id FROM ledger WHERE still_open ORDER BY pole_id LIMIT 1)")
    book = load_workbook(io.BytesIO(workbook.build(w)))
    review = book["Value review"]
    assert all(str(review[f"{c}{r}"].value).startswith("=") for c in "BCD" for r in range(2, 6))
    planner = [c for c in book["Poles"]["D"] if c.value == "=1+1"]
    assert planner and planner[0].data_type == "s"
