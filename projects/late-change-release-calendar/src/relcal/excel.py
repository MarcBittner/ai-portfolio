"""The same run as one Excel file: calendar, decisions with owner and day, messages."""

from datetime import date
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font


def _sheet(book, title, header, widths, rows):
    sheet = book.create_sheet(title)
    sheet.append(header)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append(row)
    for index, width in enumerate(widths):
        sheet.column_dimensions["ABCDEFGH"[index]].width = width
    for line in sheet.iter_rows(min_row=2):
        for cell in line:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if isinstance(cell.value, date):
                cell.number_format = "yyyy-mm-dd"
    sheet.freeze_panes = "A2"


def _decisions(data):
    today = date.fromisoformat(data["today"])
    for row in data["rows"]:
        if row["state"] == "no-go":
            failed = next(c for c in row["checks"] if c["state"] == "fails")
            yield [f"{row['name']}: {failed['label']}. {failed['note']} {row['if_not']}", row["owner"],
                   date.fromisoformat(row["decide_by_date"])]
        if row["missed_days"]:
            text = (f"{row['name']}: the contract date {row['contract_text']} is missed by {row['missed_days']} "
                    "days. Take it up with the client.")
            yield [text, "Release manager", today]
        if row["moved"]:
            yield [f"{row['name']}: send the new date to {row['client']}.", "Release manager", today]


def workbook(data):
    book = Workbook()
    book.remove(book.active)
    _sheet(book, "Calendar", ["Release", "Client", "Old date", "New date", "Test days", "Go or no-go", "Why",
                              "Sample data"], [22, 10, 12, 12, 18, 14, 80, 24],
           [[r["name"], r["client"], date.fromisoformat(r["old"]), date.fromisoformat(r["new"]), r["test_text"],
             r["state"], r["reason"], "Made up"] for r in data["rows"]])
    _sheet(book, "Decisions", ["Decision", "Owner", "By"], [90, 24, 12], list(_decisions(data)))
    _sheet(book, "Messages", ["Release", "Message (not sent)"], [22, 100],
           [[r["name"], r["message"]] for r in data["rows"] if r["message"]])
    out = BytesIO()
    book.save(out)
    return out.getvalue()
