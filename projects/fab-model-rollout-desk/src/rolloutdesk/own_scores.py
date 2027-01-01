"""The same checks on a table the reader brings. Nothing is stored."""
import csv
import io
import math

from . import rules, words
from .rules import Wafer

COLUMNS = ("lot", "wafer", "set_up", "bad", "notebook_score", "product_score", "today_alarm")
YES, NO = {"yes", "y", "true", "1"}, {"no", "n", "false", "0"}
MAX_ROWS = 5000


class BadTable(ValueError):
    """The message is shown to the reader."""


def _flag(row: dict, column: str, line: int) -> bool:
    value = row[column].strip().lower()
    if value not in YES | NO:
        raise BadTable(f"Line {line}: {column} must be yes or no, not \"{value[:30]}\".")
    return value in YES


def _number(row: dict, column: str, line: int) -> float:
    try:
        value = float(row[column])
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise BadTable(f"Line {line}: {column} must be a number, not \"{row[column].strip()[:30]}\".")
    return value


def read(text: str) -> tuple[list[str], list[Wafer]]:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise BadTable("The table is empty. Press \"Fill in an example\" to see the format.")
    first = text.splitlines()[0]
    mark = next((m for m in ("\t", ";") if m in first), ",")
    reader = csv.reader(io.StringIO(text), delimiter=mark)
    labels, wafers = [], []
    try:
        head = [h.strip().lower() for h in next(reader)]
        missing = [c for c in COLUMNS if c not in head]
        if missing:
            raise BadTable(f"The first line must name the columns. Missing: {', '.join(missing)}.")
        for cells in reader:
            line = reader.line_num
            if not any(c.strip() for c in cells):
                continue
            if len(cells) != len(head):
                raise BadTable(f"Line {line} has {len(cells)} values, the first line has {len(head)}.")
            if len(wafers) == MAX_ROWS:
                raise BadTable(f"The table has more than {MAX_ROWS} wafers.")
            row = dict(zip(head, cells, strict=True))
            labels.append(row["wafer"].strip())
            wafers.append(Wafer(row["lot"].strip(), _flag(row, "set_up", line), _flag(row, "bad", line),
                                _number(row, "notebook_score", line), _number(row, "product_score", line),
                                _flag(row, "today_alarm", line)))
    except csv.Error as error:
        raise BadTable(f"Line {reader.line_num} cannot be read as a table.") from error
    if not wafers:
        raise BadTable("The table has column names but no wafers.")
    keys = [(w.lot, label) for w, label in zip(wafers, labels, strict=True)]
    twice = next((k for k in keys if keys.count(k) > 1), None) if len(set(keys)) < len(keys) else None
    if twice:
        raise BadTable(f"Wafer {twice[1][:30]} of lot {twice[0][:30]} is listed twice.")
    mixed = {w.lot for w in wafers if w.setup} & {w.lot for w in wafers if not w.setup}
    if mixed:
        raise BadTable(f"Lot {min(mixed)[:30]} is both set-up and judged. Wafers of one lot are alike, so a lot "
                       "used for training must not be in the exam.")
    return labels, wafers


def judge(text: str, limit: float, most: float, keep_today: bool) -> dict:
    labels, wafers = read(text)
    found = rules.checks(wafers, limit, most, keep_today)
    decision = rules.decide(found)
    look = []
    for label, w in zip(labels, wafers, strict=True):
        if w.setup:
            continue
        rang = rules.alarm(w, limit, keep_today)
        why = ("Product and notebook disagree on the alarm" if (w.product > limit) != (w.notebook > limit) else
               "Bad wafer, caught today, missed by the model" if w.bad and w.today and not rang else
               "Bad wafer, missed" if w.bad and not rang else
               "Good wafer, false alarm" if not w.bad and rang else "")
        if why:
            look.append({"lot": w.lot, "wafer": label, "notebook": w.notebook, "product": w.product, "why": why})
    return {"decision": decision, "label": words.DECISION[decision], "means": words.MEANS[decision],
            "checks": words.dress(found), "look": look[:12], "more": max(0, len(look) - 12),
            "skipped": sum(w.setup for w in wafers)}
