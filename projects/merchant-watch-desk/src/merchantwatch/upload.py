"""A visitor's own daily figures, pasted as CSV."""
import csv
import io
from datetime import date

COLUMNS = ["merchant", "date", "orders", "first_due", "first_late", "refunds", "disputes"]
NUMBERS = COLUMNS[2:]
MAX_CHARS = 400_000
MAX_DAYS = 400
MAX_MERCHANTS = 100


def parse(text):
    """Return (merchants, first date). A ValueError names the line and column that are wrong."""
    if len(text) > MAX_CHARS:
        raise ValueError(f"csv: longer than {MAX_CHARS} characters")
    reader = csv.DictReader(io.StringIO(text.strip()))
    missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"csv: the first line lacks {', '.join(missing)}")
    cells = {}
    for line, row in enumerate(reader, start=2):
        name = (row["merchant"] or "").strip()[:60]
        if not name:
            raise ValueError(f"csv line {line}: merchant is empty")
        try:
            day = date.fromisoformat((row["date"] or "").strip())
        except ValueError:
            raise ValueError(f"csv line {line}: date must look like 2026-01-31") from None
        figures = {}
        for column in NUMBERS:
            value = (row[column] or "").strip()
            if not (value.isascii() and value.isdigit() and len(value) <= 9):
                raise ValueError(f"csv line {line}: {column} is not a whole number")
            figures[column] = int(value)
        cells[(name, day)] = figures
    if not cells:
        raise ValueError("csv: no rows under the first line")
    start = min(d for _, d in cells)
    days = (max(d for _, d in cells) - start).days + 1
    names = sorted({n for n, _ in cells})
    if days > MAX_DAYS or len(names) > MAX_MERCHANTS:
        raise ValueError(f"csv: at most {MAX_MERCHANTS} merchants over {MAX_DAYS} days")
    empty = dict.fromkeys(NUMBERS, 0)
    merchants = []
    for i, name in enumerate(names):
        series = [empty] * days
        for (n, d), figures in cells.items():
            if n == name:
                series[(d - start).days] = figures
        merchants.append({"id": f"u{i + 1:03d}", "name": name, "sector": "yours", "series": series})
    return merchants, start
