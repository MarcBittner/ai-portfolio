"""Reads the exports (as CSV text), checks each line, and loads them into an in-memory SQLite model."""
import csv
import io
import math
import sqlite3
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
MODEL = (HERE / "model.sql").read_text()
COLUMNS = {
    "calendar": ["event", "crew", "job", "start", "end", "version"],
    "jobs": ["job", "name", "state", "lat", "lon", "tons", "ready"],
    "tons_log": ["date", "crew", "job", "tons"],
    "machines": ["crew", "serial", "model"],
    "readings": ["serial", "date", "meter", "idle_hours", "lat", "lon"],
    "time_off": ["crew", "role", "from", "to"],
}
DATES = {"start", "end", "date", "from", "to", "ready"}
NUMBERS = {"tons": (0, 5_000_000), "meter": (0, 200_000), "idle_hours": (0, 24), "lat": (-90, 90), "lon": (-180, 180),
           "version": (0, 1_000_000_000)}
MAY_BE_EMPTY = {"ready", "idle_hours", "state", "model"}
UNIQUE = {"calendar": ["event"], "jobs": ["job"], "tons_log": ["date", "crew", "job"], "machines": ["serial"],
          "readings": ["serial", "date"], "time_off": []}
MAX_ROWS = 4000


class TableError(Exception):
    def __init__(self, table, line, message):
        super().__init__(message)
        self.table, self.line, self.message = table, line, message


def sample_tables():
    return {name: (HERE / "sample" / f"{name}.csv").read_text() for name in COLUMNS}


def _value(table, line, col, text):
    text = (text or "").strip()
    if not text:
        if col in MAY_BE_EMPTY:
            return None
        raise TableError(table, line, f"{col} is empty.")
    if len(text) > 80:
        raise TableError(table, line, f"{col} is longer than 80 characters.")
    if col in DATES:
        try:
            if len(text) != 10:
                raise ValueError
            day = date.fromisoformat(text)
            if not 2000 <= day.year <= 2100:
                raise ValueError
            return day
        except ValueError:
            raise TableError(table, line, f'{col} is "{text[:20]}". Write a date like 2026-03-10.') from None
    if col in NUMBERS:
        low, high = NUMBERS[col]
        try:
            number = float(text)
        except ValueError:
            number = math.nan
        if not low <= number <= high:
            raise TableError(table, line, f'{col} is "{text[:20]}". It must be a number from {low:,} to {high:,}.')
        return int(number) if col == "version" else number
    return text


def read_table(table, text):
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    try:
        head = [h.strip().lower() for h in next(reader, [])]
        if missing := [c for c in COLUMNS[table] if c not in head]:
            raise TableError(table, 1, f"The first line must name these columns: {', '.join(COLUMNS[table])}. "
                                       f"Missing: {', '.join(missing)}.")
        at = {c: head.index(c) for c in COLUMNS[table]}
        rows, seen = [], {}
        for cells in reader:
            line = reader.line_num
            if not any(c.strip() for c in cells):
                continue
            row = {c: _value(table, line, c, cells[i] if i < len(cells) else "") for c, i in at.items()}
            if key := tuple(row[c] for c in UNIQUE[table]):
                if key in seen:
                    raise TableError(table, line, f"This repeats line {seen[key]}: {', '.join(str(k) for k in key)}.")
                seen[key] = line
            row["line"] = line
            rows.append(row)
            if len(rows) > MAX_ROWS:
                raise TableError(table, line, f"A table may hold {MAX_ROWS:,} rows.")
    except csv.Error as e:
        raise TableError(table, reader.line_num, f"This line is not valid CSV: {e}.") from None
    return rows


def write_calendar(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS["calendar"])
    for r in sorted(rows, key=lambda r: (r["crew"], r["start"], r["event"])):
        w.writerow([r[c] for c in COLUMNS["calendar"]])
    return out.getvalue()


def miles(lat1, lon1, lat2, lon2):
    a1, a2 = math.radians(lat1), math.radians(lat2)
    h = math.sin((a2 - a1) / 2) ** 2 + math.cos(a1) * math.cos(a2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


class Workdays:
    """Counts Monday to Friday from today: today is 0, the last working day before it is -1."""

    def __init__(self, today):
        if not 2000 <= today.year <= 2100:
            raise TableError("settings", 1, "Choose a day between 2000 and 2100.")
        if today.weekday() > 4:
            raise TableError("settings", 1, f"{today} is a weekend. Choose a working day.")
        self.monday = today - timedelta(days=today.weekday())
        self.shift = today.weekday()

    def index(self, day):
        weeks, dow = divmod((day - self.monday).days, 7)
        return weeks * 5 + min(dow, 5) - self.shift  # a weekend counts as the Monday after it

    def day(self, index):
        weeks, dow = divmod(index + self.shift, 5)
        return self.monday + timedelta(days=weeks * 7 + dow)

    def last(self, day):
        """Index of the last working day on or before `day`."""
        while day.weekday() > 4:
            day -= timedelta(days=1)
        return self.index(day)


class Data:
    def __init__(self, tables):
        if missing := [t for t in COLUMNS if t not in tables]:
            raise TableError(missing[0], 1, f"The table {missing[0]} is missing.")
        rows = {name: read_table(name, tables[name]) for name in COLUMNS}
        self.calendar, self.time_off, self.machines = rows["calendar"], rows["time_off"], rows["machines"]
        for e in self.calendar:
            if e["end"] < e["start"]:
                raise TableError("calendar", e["line"], f"{e['event']} ends before it starts.")
        self.jobs = {j["job"]: j for j in rows["jobs"]}
        for name in ("calendar", "tons_log"):
            for r in rows[name]:
                if r["job"] not in self.jobs:
                    raise TableError(name, r["line"], f'Job "{r["job"]}" is not in the jobs table.')
        self.crews = sorted({r["crew"] for r in self.calendar + self.machines})
        if not self.crews:
            raise TableError("calendar", 1, "There is no crew in the calendar or the machine list.")
        if len(self.crews) > 60:
            raise TableError("calendar", 1, "At most 60 crews can be checked at once.")
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(MODEL)
        for name in ("calendar", "jobs", "tons_log", "machines", "readings"):
            cols = COLUMNS[name]
            self.db.executemany(
                f"INSERT INTO {name} VALUES ({','.join('?' * len(cols))})",
                [[v.isoformat() if isinstance(v := r[c], date) else v for c in cols] for r in rows[name]])

    def query(self, sql, *args):
        return [dict(r) for r in self.db.execute(sql, args)]

    def close(self):
        self.db.close()
