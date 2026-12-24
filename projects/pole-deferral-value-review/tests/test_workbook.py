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


def test_recalculated_workbook_equals_the_page_also_after_a_new_rate(tmp_path):
    w = Workspace.sample(DATA)
    w.load_late(w.late_text())
    path = tmp_path / "review.xlsx"
    path.write_bytes(workbook.build(w))
    model = formulas.ExcelModel().loads(str(path)).finish()
    same(model.calculate(), w)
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
