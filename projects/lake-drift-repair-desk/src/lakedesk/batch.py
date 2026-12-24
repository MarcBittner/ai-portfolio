"""Reads a pasted batch, JSON lines or CSV, the way a landing job would: types come from the values."""
import csv
import io
import json
import math
import re
from datetime import datetime

from .lake import NAME, LakeError

MAX_ROWS, MAX_COLUMNS = 2000, 40
WHOLE = re.compile(r"-?(0|[1-9]\d{0,17})")
DECIMAL = re.compile(r"-?\d+\.\d+")


def _json_rows(text: str) -> list[dict]:
    rows = []
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (ValueError, RecursionError) as e:
            raise LakeError(f"Line {i} is not valid JSON. Put one record on each line.") from e
        if not isinstance(row, dict):
            raise LakeError(f"Line {i} is not a record like {{\"column\": value}}.")
        for k, v in row.items():
            if isinstance(v, (dict, list)):
                raise LakeError(f"Line {i}: {k} holds a nested value. This desk reads flat records.")
        rows.append(row)
    return rows


def _csv_value(v: str | None):
    if v is None or v == "":
        return None
    if WHOLE.fullmatch(v):
        return int(v)
    if DECIMAL.fullmatch(v):
        return float(v)
    return {"true": True, "false": False}.get(v.lower(), v)


def _csv_rows(text: str) -> list[dict]:
    try:
        lines = list(csv.reader(io.StringIO(text.strip())))
    except csv.Error as e:
        raise LakeError(f"This is not readable CSV: {e}.") from e
    head = [h.strip() for h in lines[0]]
    if len(set(head)) != len(head):
        raise LakeError("Two columns in the first line have the same name.")
    for i, cells in enumerate(lines[1:], 2):
        if cells and len(cells) != len(head):
            raise LakeError(f"Line {i} has {len(cells)} values, the first line names {len(head)} columns.")
    return [dict(zip(head, map(_csv_value, c), strict=True)) for c in lines[1:] if c]


def _check_value(line: int, name: str, v) -> None:
    if isinstance(v, float) and not math.isfinite(v) or type(v) is int and abs(v) >= 10**38:
        raise LakeError(f"Record {line}: {name[:60]} is not a number this desk can store.")
    if isinstance(v, str) and any("\ud800" <= c <= "\udfff" for c in v):
        raise LakeError(f"Record {line}: {name[:60]} holds a broken character.")


def _type(values: list, table_type: str | None) -> tuple[str, list]:
    real = [v for v in values if v is not None]
    if not real:
        return table_type or "string", values
    if all(isinstance(v, bool) for v in real):
        return "boolean", values
    if all(isinstance(v, int) and not isinstance(v, bool) for v in real):
        if all(-2**31 <= v < 2**31 for v in real):
            return "int", values
        if all(-2**63 <= v < 2**63 for v in real):
            return "bigint", values
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in real):
        return "double", [None if v is None else float(v) for v in values]
    if table_type in ("timestamp", "date"):
        try:
            return "timestamp", [None if v is None else datetime.fromisoformat(v).replace(tzinfo=None) for v in values]
        except (ValueError, TypeError):
            pass
    return "string", [None if v is None else v if isinstance(v, str) else json.dumps(v) for v in values]


def read(text: str, table_types: dict[str, str]) -> tuple[list[tuple[str, str]], list[tuple]]:
    if not text.strip():
        raise LakeError("Paste at least one record.")
    rows = _json_rows(text) if text.lstrip().startswith(("{", "[")) else _csv_rows(text)
    if not rows:
        raise LakeError("There is a first line with names but no record under it.")
    names = list(dict.fromkeys(k for r in rows for k in r))
    if not names:
        raise LakeError("The records have no columns.")
    if len(rows) > MAX_ROWS or len(names) > MAX_COLUMNS:
        raise LakeError(f"At most {MAX_ROWS} records and {MAX_COLUMNS} columns, please.")
    for n in names:
        if not NAME.fullmatch(n) or n == "run":
            raise LakeError(f'"{n[:60]}" cannot be a column name. Use lower case letters, digits and _.')
    for i, r in enumerate(rows, 1):
        for n, v in r.items():
            _check_value(i, n, v)
    columns, data = [], []
    for n in names:
        t, values = _type([r.get(n) for r in rows], table_types.get(n))
        columns.append((n, t))
        data.append(values)
    return columns, list(zip(*data, strict=True))
