"""The value review as an Excel file. Everything that can be a formula is one, and the Assumptions sheet drives them."""
import io
import re
import zipfile
from datetime import date
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .rules import LINKS
from .workspace import Workspace

HEAD = PatternFill("solid", fgColor="DDE6EC")
INPUT = PatternFill("solid", fgColor="FFF4CC")
MONEY = "$#,##0"
SHARE = "MAX(0,1-((1+{g})/(1+{r}))^{n})"
WORDS = {"keep": "keep", "replace": "replace", "measure": "measure first"}


def share_of(g: float, r: float, n: float) -> float:
    return max(0, 1 - ((1 + g) / (1 + r)) ** n)


NOT_COUNTED = [
    ("Safety. A pole that stays because it is strong enough has no dollar value here, and a weak pole that is found "
    "has none either."),
    "Accidents, fires and outages that did or did not happen.",
    "The full avoided cost. It is shown beside the value, because a deferred pole is still paid for later.",
    "Poles that pass only on assumed values. Someone has to measure them first.",
    "Orders that were changed before the result was known.",
    "The cost of field visits and of the model itself.",
    "Reinforced poles. They have their own line, with the reinforcement cost taken off.",
]


def _put(ws, row: int, values: list, formats: dict[int, str] | None = None) -> None:
    for column, value in enumerate(values, start=1):
        cell = ws.cell(row, column)
        if isinstance(value, Formula):
            cell.value = value.text
            ws.parent.results[ws.title, cell.coordinate] = value.result
        else:
            cell.value = value
            if isinstance(value, str):
                # Text from a customer's file must never become a formula.
                cell.data_type = "s"
        if formats and column in formats:
            cell.number_format = formats[column]
        elif isinstance(value, date):
            cell.number_format = "yyyy-mm-dd"


class Formula:
    def __init__(self, text: str, result: float | str):
        self.text, self.result = "=" + text, result


class Book(Workbook):
    def __init__(self) -> None:
        super().__init__()
        self.results: dict[tuple[str, str], float | str] = {}

    def to_bytes(self) -> bytes:
        """The library writes a formula without its result, and a reader that does not calculate shows an empty cell."""
        plain, out = io.BytesIO(), io.BytesIO()
        self.save(plain)
        with zipfile.ZipFile(plain) as old, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as new:
            for item in old.infolist():
                data = old.read(item)
                sheet = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", item.filename)
                if sheet:
                    title = self.worksheets[int(sheet[1]) - 1].title

                    def with_result(found: re.Match, title: str = title) -> str:
                        ref, attributes, formula = found.groups()
                        result = self.results[title, ref]
                        kind = ' t="str"' if isinstance(result, str) else ""
                        return f'<c r="{ref}"{attributes}{kind}>{formula}<v>{escape(str(result))}</v></c>'
                    data = re.sub(r'<c r="([A-Z]+\d+)"([^>]*)>(<f>[^<]*</f>)<v ?/></c>', with_result, data.decode()).encode()
                new.writestr(item.filename, data)
        return out.getvalue()


def _head(ws, names: list[str], widths: dict[int, int] | None = None, row: int = 1) -> None:
    _put(ws, row, names)
    for column in range(1, len(names) + 1):
        cell = ws.cell(row, column)
        cell.font, cell.fill = Font(bold=True), HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[get_column_letter(column)].width = (widths or {}).get(column, 14)
    ws.freeze_panes = ws.cell(row + 1, 1)


def build(w: Workspace) -> bytes:
    book = Book()
    review = book.active
    review.title = "Value review"
    a = _assumptions(book.create_sheet("Assumptions"), w)
    last = _poles(book.create_sheet("Poles"), w, a)
    quarters = w.quarters()
    if quarters:
        end = _signed_poles(book.create_sheet("Signed poles"), w, quarters, a)
    _review(review, w, a, last, quarters, end if quarters else 0)
    _cards(book.create_sheet("Crew cards"), w)
    _orders(book.create_sheet("Orders to stop"), w)
    ws = book.create_sheet("Not counted")
    _head(ws, ["What this review does not count"], {1: 110})
    for i, line in enumerate(NOT_COUNTED, start=2):
        _put(ws, i, [line])
        ws.cell(i, 1).alignment = Alignment(wrap_text=True)
    book.calculation.fullCalcOnLoad = True
    return book.to_bytes()


def _assumptions(ws, w: Workspace) -> dict[str, str]:
    v = w.assumptions
    _head(ws, ["Assumption (yellow cells are yours to change)", "Value", "Note"], {1: 48, 2: 16, 3: 80})
    lines = [
        ("discount_rate", "Discount rate", "0.0%", "Your finance team's rate."),
        ("cost_growth", "Yearly growth of replacement cost", "0.0%", "Assumption."),
        ("deferral_years", "Years a proven pole is deferred", "0", "A moved order counts only the years it was moved."),
        ("reinforce_cost", "Cost of reinforcing one pole", MONEY, "Assumption."),
        ("reinforce_years", "Years a reinforcement lasts", "0", "Assumption."),
        ("target_poles", "Replacements to defer under the contract", "0", "From the agreement."),
        ("target_date", "Contract date", "yyyy-mm-dd", "From the agreement."),
        ("closed_through", "Finance periods closed through", "yyyy-mm-dd", "Later changes are used, but not booked."),
    ]
    where = {}
    for row, (name, label, form, note) in enumerate(lines, start=2):
        _put(ws, row, [label, v[name], note], {2: form})
        ws.cell(row, 2).fill = INPUT
        where[name] = f"Assumptions!$B${row}"
    row = len(lines) + 3
    _put(ws, row, ["Value of deferring, as a share of the cost",
                   Formula(SHARE.format(g="B3", r="B2", n="B4"),
                           share_of(v["cost_growth"], v["discount_rate"], v["deferral_years"])),
                   "1 - ((1 + cost growth) / (1 + discount rate)) ^ years. Not below zero."], {2: "0.0000"})
    where["share"] = f"Assumptions!$B${row}"
    _put(ws, row + 2, ["Rules used", "", "Screening check, not a design."])
    for i, link in enumerate(LINKS.values(), start=row + 3):
        _put(ws, i, [link["name"], "", link["url"]])
    return where


POLE_HEAD = ["Pole", "District", "Circuit", "Planner", "Planned cost", "Lowest safety factor", "Highest safety factor",
             "Replacement limit", "Circumference and shell measured, or from your model (1 = yes)", "Decision",
             "Result date", "Work order", "Order type", "Order state", "Order changed", "Years moved", "Proven", "Used",
             "Booked", "Spent anyway", "Value proven", "Value used", "Value booked"]


def _poles(ws, w: Workspace, a: dict[str, str]) -> int:
    _head(ws, POLE_HEAD, {4: 16, 9: 22})
    share = SHARE.format(g=a["cost_growth"], r=a["discount_rate"], n="{n}")
    n = a["deferral_years"]
    for i, r in enumerate(w.ledger_rows("planned"), start=2):
        _put(ws, i, [
            r["pole_id"], r["district"], r["circuit"], r["planner"], r["cost"], r["low"], r["high"], r["at_least"],
            int(r["measured"]),
            Formula(f'IF(F{i}>=H{i},"keep",IF(G{i}<H{i},"replace","measure first"))', WORDS[r["decision"]]),
            r["result_date"], r["order_id"], r["order_type"], r["state"], r["changed_date"], r["years_moved"],
            Formula(f'IF(AND(J{i}="keep",I{i}=1),1,0)', int(r["proven"])),
            Formula(f'IF(AND(Q{i}=1,M{i}="replace",OR(N{i}="cancelled",N{i}="moved"),K{i}>0,O{i}>=K{i}),1,0)',
                    int(r["used"])),
            Formula(f'IF(AND(R{i}=1,O{i}<={a["closed_through"]}),1,0)', int(r["booked"])),
            Formula(f'IF(AND(Q{i}=1,M{i}="replace",N{i}="done",K{i}>0,O{i}>=K{i}),1,0)', int(r["spent_anyway"])),
            Formula(f"Q{i}*E{i}*{a['share']}", r["value_proven"]),
            Formula(f"R{i}*E{i}*" + (a["share"] if r["years_moved"] is None else share.format(n=f"MIN({n},P{i})")), r["value_used"]),
            Formula(f"S{i}*V{i}", r["value_booked"]),
        ], {5: MONEY, 6: "0.00", 7: "0.00", 8: "0.00", 16: "0.0", 21: MONEY, 22: MONEY, 23: MONEY})
        last = i
    return last


def _signed_poles(ws, w: Workspace, quarters: list[dict], a: dict[str, str]) -> int:
    _head(ws, ["Quarter", "Pole", "Planned cost", "Years moved", "Signed as used", "Signed as booked",
               "Proven today", "Used today", "Signed discount rate", "Signed cost growth", "Signed years deferred",
               "Change in proven value", "Change in used value"])
    rates = {q["quarter"]: q for q in quarters}
    now, then = SHARE.format(g=a["cost_growth"], r=a["discount_rate"], n="{n}"), SHARE.format(g="J{i}", r="I{i}", n="{n}")
    n, v = a["deferral_years"], w.assumptions

    def moved_value(r: dict, q: dict, kept: bool, years: float | None) -> float:
        today, then = (share_of(x["cost_growth"], x["discount_rate"],
                                x["deferral_years"] if years is None else min(x["deferral_years"], years)) for x in (v, q))
        return r["cost"] * (kept * today - then)

    for i, r in enumerate(w.signed_rows(), start=2):
        q = rates[r["quarter"]]
        used_change = moved_value(r, q, r["still_used"], r["years_moved"]) if r["used"] else 0
        signed = then.replace("{i}", str(i))
        if not r["used"]:
            used = Formula("0", 0)
        elif r["years_moved"] is None:
            used = Formula(f"C{i}*(H{i}*{a['share']}-{signed.format(n=f'K{i}')})", used_change)
        else:
            used = Formula(f"C{i}*(H{i}*{now.format(n=f'MIN({n},D{i})')}-{signed.format(n=f'MIN(K{i},D{i})')})",
                           used_change)
        _put(ws, i, [r["quarter"], r["pole_id"], r["cost"], r["years_moved"], int(r["used"]), int(r["booked"]),
                     int(r["still_proven"]), int(r["still_used"]), q["discount_rate"], q["cost_growth"],
                     q["deferral_years"], Formula(f"C{i}*(G{i}*{a['share']}-{signed.format(n=f'K{i}')})",
                                             moved_value(r, q, r["still_proven"], None)), used],
             {3: MONEY, 4: "0.0", 9: "0.0%", 10: "0.0%", 12: MONEY, 13: MONEY})
        last = i
    return last


def _review(ws, w: Workspace, a: dict[str, str], last: int, quarters: list[dict], end: int) -> None:
    def col(c: str) -> str:
        return f"Poles!${c}$2:${c}${last}"

    page = w.summary()
    _head(ws, [f"Value review {page['quarter']}", "Poles", "Planned replacement cost", "Value of deferring", "How it is counted"],
          {1: 38, 2: 14, 3: 20, 4: 20, 5: 80})
    target = a["target_poles"]
    now = page["values"] | {"agreed": page["values"]["agreed"] or {"poles": 0, "dollars": 0, "value": 0}}
    lines = [
        ("Agreed", f"{target}", f"ROUND({target}*AVERAGE({col('E')}),2)",
         f"ROUND({target}*AVERAGE({col('E')})*{a['share']},2)", "The contract's number of poles at the average planned cost."),
        *[(name, f"SUM({col(flag)})", f"ROUND(SUMPRODUCT({col(flag)},{col('E')}),2)", f"ROUND(SUM({col(value)}),2)", how)
          for name, flag, value, how in (
              ("Proven", "Q", "U", "In the plan, and the check says keep on measured strength."),
              ("Used", "R", "V", "Proven, and the order was cancelled or moved on or after the result date."),
              ("Booked", "S", "W", "Used, and the finance period of the change is closed."))]]
    for i, (name, *texts, how) in enumerate(lines, start=2):
        results = now[name.lower()]
        _put(ws, i, [name, *(Formula(t, results[k]) for t, k in zip(texts, ("poles", "dollars", "value"), strict=True)), how],
             {3: MONEY, 4: MONEY})
        ws.cell(i, 1).font = Font(bold=True)
    _put(ws, 7, ["Gap between proven and used",
                 *(Formula(f"{c}3-{c}4", round(now["proven"][k] - now["used"][k], 2))
                   for c, k in (("B", "poles"), ("C", "dollars"), ("D", "value"))),
                 "What the meeting is about."], {3: MONEY, 4: MONEY})
    _put(ws, 8, ["Replaced although proven good", Formula(f"SUM({col('T')})", page["spent_anyway"]["poles"]),
                 Formula(f"ROUND(SUMPRODUCT({col('T')},{col('E')}),2)", page["spent_anyway"]["dollars"]), "",
                 "Spent anyway. Not in the value."], {3: MONEY})
    for i, step in enumerate(page["steps"][:3], start=10):
        word = WORDS.get(step["key"])
        poles = f"COUNTA({col('A')})" if word is None else f'COUNTIF({col("J")},"{word}")'
        cost = f"SUM({col('E')})" if word is None else f'SUMIF({col("J")},"{word}",{col("E")})'
        _put(ws, i, [step["label"], Formula(poles, step["poles"]), Formula(f"ROUND({cost},2)", step["dollars"])], {3: MONEY})
    if not quarters:
        return
    row = 15
    _head(ws, ["Signed quarters (running totals)", "Poles, as signed", "Value, as signed", "Restated by", "Reason"],
          {1: 38, 2: 14, 3: 20, 4: 20, 5: 80}, row)
    ws.freeze_panes = None

    def signed(c: str) -> str:
        return f"'Signed poles'!${c}$2:${c}${end}"
    for q in quarters:
        name = q["quarter"]
        changes = {
            "agreed": f"{q['agreed_cost']}*({a['share']}-" + SHARE.format(
                g=q["cost_growth"], r=q["discount_rate"], n=q["deferral_years"]) + ")",
            "proven": f'SUMIF({signed("A")},"{name}",{signed("L")})',
            "used": f'SUMIF({signed("A")},"{name}",{signed("M")})',
            "booked": f'SUMIFS({signed("M")},{signed("A")},"{name}",{signed("F")},1)'}
        for step, change in changes.items():
            row += 1
            s = q["signed"][step]
            _put(ws, row, [f"{name} {step}", s["poles"], s["value"], Formula(f"ROUND({change},2)", q["restated"][step]["value"]),
                           "; ".join(q["reasons"]) if step == "agreed" else ""], {3: MONEY, 4: MONEY})
    _put(ws, row + 2, [("Signed numbers are fixed. The restated column follows the Assumptions sheet and today's orders. "
                       "The reason is the one at the time of the download.")])


def _cards(ws, w: Workspace) -> None:
    _head(ws, ["Pole", "District", "Circuit", "What to measure", "Also record", "Planned cost waiting on it", "Measured value",
               "Date", "Crew"], {4: 90, 5: 40})
    for i, r in enumerate(w.ledger_rows("measure"), start=2):
        v = r["visit"]
        _put(ws, i, [r["pole_id"], r["district"], r["circuit"], v["text"][0].upper() + v["text"][1:],
                     ", ".join(v["also_record"]), r["cost"]], {6: MONEY})


def _orders(ws, w: Workspace) -> None:
    _head(ws, ["Work order", "Pole", "District", "Planner", "Due", "Planned cost", "Value of deferring"], {4: 18})
    for i, r in enumerate(w.ledger_rows("still_open"), start=2):
        _put(ws, i, [r["order_id"], r["pole_id"], r["district"], r["planner"], r["due_date"], r["cost"],
                     r["value_proven"]], {6: MONEY, 7: MONEY})
