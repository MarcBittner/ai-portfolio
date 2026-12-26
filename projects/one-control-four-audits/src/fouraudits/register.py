"""Reads an evidence register pasted from a spreadsheet: control, system, date, value."""
import csv
import io

from pydantic import ValidationError

from .model import Book, Evidence

NEEDED = ("control", "system", "date", "value")
MAX_ROWS = 3000


class RegisterError(Exception):
    def __init__(self, problems: list[str]):
        self.problems = problems


def read(text: str, book: Book) -> list[Evidence]:
    text = text.lstrip("\ufeff").replace("\x00", "")
    first = text.strip().split("\n", 1)[0]
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter="\t" if "\t" in first else ","))
    except csv.Error:
        raise RegisterError(["This cannot be read as CSV. Look for a quote that is not closed."]) from None
    lines = [(n, [c.strip() for c in row]) for n, row in enumerate(rows, 1) if any(c.strip() for c in row)]
    if not lines:
        raise RegisterError(["The register is empty."])
    head = [c.lower() for c in lines[0][1]]
    if missing := [c for c in NEEDED if c not in head]:
        raise RegisterError([f"The first line must name the columns control, system, date and value. Missing: {', '.join(missing)}."])
    if len(lines) - 1 > MAX_ROWS:
        raise RegisterError([f"The register has {len(lines) - 1} rows. The limit is {MAX_ROWS}."])
    controls = {k.lower(): c.id for c in book.controls for k in (c.id, c.name)}
    systems = {k.lower(): s.id for s in book.systems for k in (s.id, s.name)}
    out, problems = [], []
    for n, row in lines[1:]:
        cell = {c: row[head.index(c)] if head.index(c) < len(row) else "" for c in NEEDED}
        wrong = []
        if not (control := controls.get(cell["control"].lower())):
            wrong.append(f'no control is called "{cell["control"][:40]}"')
        if not (system := systems.get(cell["system"].lower())):
            wrong.append(f'no system is called "{cell["system"][:40]}"')
        elif control and system not in next(c for c in book.controls if c.id == control).systems:
            wrong.append(f"{cell['control'][:40]} is not tested on {cell['system'][:40]}")
        e = None
        try:
            e = Evidence(control="x", system="x", date=cell["date"], value=cell["value"].replace(",", "").rstrip("% "))
            if control and e.value > 100 and next(c for c in book.controls if c.id == control).unit == "%":
                wrong.append("a percentage cannot be over 100")
            if e.date > book.as_of:
                wrong.append(f"the date is after today, {book.as_of}")
        except ValidationError as err:
            for x in err.errors():
                wrong.append("the date must look like 2027-01-08" if x["loc"][0] == "date" else "the value must be a number, 0 or more")
        if wrong:
            problems.append(f"Line {n}: {'; '.join(wrong)}.")
        else:
            out.append(e.model_copy(update={"control": control, "system": system}))
    if problems:
        raise RegisterError(problems[:10] + ([f"And {len(problems) - 10} more lines with a fault."] if len(problems) > 10 else []))
    if not out:
        raise RegisterError(["The register has no reading."])
    return out
