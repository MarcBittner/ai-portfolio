"""The work list as a sheet: one row per piece of work, pasted from a spreadsheet or a CSV file."""
import csv
import io
import re

from pydantic import ValidationError

from .models import PURPOSE_NAMES, ROLES, WEEKS, Portfolio, Work

COLUMNS = ["name", "purpose", "tables", "method", "host", "human_review", "smallest_cell",
           *(f"{r}_weeks" for r in ROLES), "value_k", "penalty_k", "due_week", "running"]
NEEDED = ("name", "purpose", "tables", "method", "value_k")
YES, NO = ("yes", "y", "true", "1"), ("no", "n", "false", "0", "")


class SheetError(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def to_csv(p: Portfolio) -> str:
    names = {t.id: t.name for t in p.tables}
    out = io.StringIO()
    rows = csv.writer(out, lineterminator="\n")
    rows.writerow(COLUMNS)
    for w in p.works:
        tables = "; ".join(names[u.table] + (f" (optional {u.share_lost}%)" if u.share_lost is not None else "")
                           for u in w.uses)
        rows.writerow([w.name, PURPOSE_NAMES[w.purpose], tables, w.method, w.host, "yes" if w.human_review else "no",
                       w.smallest_cell or "", *(f"{w.effort.get(r, 0):g}" for r in ROLES), w.value_k, w.penalty_k,
                       w.due_week, "yes" if w.running else "no"])
    return out.getvalue()


def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.strip().lower()).strip("_")


def _flag(text: str, default: bool) -> bool:
    low = text.strip().lower()
    if low == "":
        return default
    if low in YES:
        return True
    if low in NO:
        return False
    raise ValueError(f"'{text}' is not yes or no")


def _number(row: dict, key: str, default: float) -> float:
    raw = (row.get(key) or "").strip().replace("$", "").replace(",", "")
    try:
        return float(raw) if raw else default
    except ValueError:
        raise ValueError(f"{key} is '{row[key]}', which is not a number") from None


def from_csv(text: str, p: Portfolio) -> list[Work]:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise SheetError(["The sheet is empty"])
    delimiter = "\t" if "\t" in text.splitlines()[0] else ","
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    except csv.Error as e:
        raise SheetError([f"The sheet cannot be read: {e}"]) from None
    head = [_key(c) for c in rows[0]]
    missing = [c for c in NEEDED if c not in head]
    if missing:
        raise SheetError([f"The first row must name the columns. Missing: {', '.join(missing)}"])
    unknown = [c for c in head if c and c not in COLUMNS]
    if unknown:
        raise SheetError([f"Unknown column: {', '.join(unknown)}. Known columns: {', '.join(COLUMNS)}"])

    tables = {_key(t.name): t.id for t in p.tables} | {_key(t.id): t.id for t in p.tables}
    old = {_key(w.name): w for w in p.works}
    works, problems, used = [], [], set()
    for n, cells in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in cells):
            continue
        row = dict(zip(head, cells, strict=False))
        try:
            name = (row.get("name") or "").strip()
            uses = []
            for part in filter(str.strip, (row.get("tables") or "").split(";")):
                m = re.fullmatch(r"\s*(.*?)\s*(?:\(\s*optional\s*(\d+)?\s*%?\s*\))?\s*", part, re.IGNORECASE)
                if _key(m[1]) not in tables:
                    raise ValueError(f"no table is called '{m[1]}'")
                optional = "(" in part[len(m[1]):]
                uses.append({"table": tables[_key(m[1])], "share_lost": int(m[2] or 0) if optional else None})
            i = old[_key(name)].id if _key(name) in old else _key(name)[:32].replace("_", "-") or "work"
            while i in used:
                i += "-2"
            cell = _number(row, "smallest_cell", 0)
            work = Work(
                id=i, name=name, purpose=_key(row.get("purpose") or ""), uses=uses,
                method=_key(row.get("method") or ""), host=_key(row.get("host") or "") or "own",
                human_review=_flag(row.get("human_review") or "", True), smallest_cell=cell or None,
                effort={r: _number(row, f"{r}_weeks", 0) for r in ROLES},
                value_k=_number(row, "value_k", 0), penalty_k=_number(row, "penalty_k", 0),
                due_week=_number(row, "due_week", WEEKS), running=_flag(row.get("running") or "", False))
        except ValidationError as e:
            first = e.errors()[0]
            problems.append(f"Row {n}: {'.'.join(str(x) for x in first['loc'])}: {first['msg']}")
            continue
        except ValueError as e:
            problems.append(f"Row {n}: {e}")
            continue
        used.add(i)
        works.append(work)
    if not works and not problems:
        problems.append("The sheet has a header but no work")
    if len(works) > 12:
        problems.append(f"The planner takes 12 pieces of work at a time. This sheet has {len(works)}")
    if problems:
        raise SheetError(problems)
    return works
