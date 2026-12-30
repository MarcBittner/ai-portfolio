"""Reconcile two CSV extracts by a key column: what was lost, added, doubled or changed."""

import csv
import io

MAX_ROWS = 5000
SHOWN = 50


class BadInput(ValueError):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


def read(text: str, key: str, field: str) -> tuple[list[str], dict[str, list[dict]]]:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise BadInput(field, "is empty: paste a CSV with a header row")
    first = text.split("\n", 1)[0]
    delimiter = max(",;\t|", key=first.count)
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    try:
        columns = [c.strip() for c in reader.fieldnames or []]
        reader.fieldnames = columns
        if key not in columns:
            raise BadInput("key", f"'{key}' is not a column of {field}; it has: {', '.join(columns)}")
        rows: dict[str, list[dict]] = {}
        for n, row in enumerate(reader, start=1):
            if n > MAX_ROWS:
                raise BadInput(field, f"has more than {MAX_ROWS} rows")
            record = {c: (row.get(c) or "").strip() for c in columns}
            rows.setdefault(record[key], []).append(record)
    except csv.Error as error:
        raise BadInput(field, f"is not readable CSV: {error}") from error
    return columns, rows


def compare(source: str, target: str, key: str) -> dict:
    key = key.strip()
    source_cols, a = read(source, key, "source")
    target_cols, b = read(target, key, "target")
    shared = [c for c in source_cols if c in target_cols and c != key]
    changed = [
        {"key": k, "column": c, "source": a[k][-1][c], "target": b[k][-1][c]}
        for k in a
        if k in b
        for c in shared
        if a[k][-1][c] != b[k][-1][c]
    ]
    groups = {
        "missing": [k for k in a if k not in b],
        "extra": [k for k in b if k not in a],
        "duplicated_in_target": [k for k, v in b.items() if len(v) > 1],
        "duplicated_in_source": [k for k, v in a.items() if len(v) > 1],
    }
    return {
        "source_rows": sum(map(len, a.values())),
        "target_rows": sum(map(len, b.values())),
        "compared_columns": shared,
        "columns_missing_in_target": [c for c in source_cols if c not in target_cols],
        "totals": {**{g: len(v) for g, v in groups.items()}, "changed": len(changed)},
        **{g: v[:SHOWN] for g, v in groups.items()},
        "changed": changed[:SHOWN],
        "clean": not (any(groups.values()) or changed or set(source_cols) - set(target_cols)),
    }
