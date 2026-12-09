"""Compare source rows with warehouse rows at three depths: counts, schema, values."""

from __future__ import annotations

import hashlib
from collections import Counter


def checksum(rows: list[dict], column: str) -> str:
    h = hashlib.sha256()
    for r in sorted(rows, key=lambda r: r["id"]):
        h.update(f"{r['id']}={r.get(column)!r};".encode())
    return h.hexdigest()[:10]


def reconcile(source: list[dict], target: list[dict]) -> dict:
    src = {r["id"]: r for r in source}
    tgt = {r["id"]: r for r in target}
    src_cols = list(source[0]) if source else []
    tgt_cols = set(target[0]) if target else set(src_cols)
    seen = Counter(r["id"] for r in target)
    duplicates = sorted(i for i, n in seen.items() if n > 1)
    extra = sorted(set(tgt) - set(src))
    missing = sorted(set(src) - set(tgt))
    missing_cols = [c for c in src_cols if c not in tgt_cols]
    columns = []
    for col in src_cols:
        if col in missing_cols:
            columns.append({"column": col, "source": checksum(source, col), "target": None,
                            "differing": len(src), "to_null": 0, "sample": []})
            continue
        bad = sorted(i for i in set(src) & set(tgt) if src[i][col] != tgt[i][col])
        columns.append({
            "column": col, "source": checksum(source, col), "target": checksum(target, col),
            "differing": len(bad), "to_null": sum(tgt[i][col] is None for i in bad),
            "sample": bad[:5]})
    counts_match = len(source) == len(target)
    values_match = not any(c["differing"] for c in columns)
    return {
        "source_rows": len(source), "target_rows": len(target), "counts_match": counts_match,
        "extra_ids": extra[:5], "extra": len(extra),
        "missing_ids": missing[:5], "missing": len(missing),
        "duplicate_ids": duplicates[:5], "duplicates": len(duplicates),
        "missing_columns": missing_cols, "columns": columns,
        "clean": counts_match and values_match and not (extra or missing or duplicates
                                                        or missing_cols),
    }


def evidence(report: dict, log: list[str]) -> list[dict]:
    items = [f"row count: source {report['source_rows']}, warehouse {report['target_rows']}",
             f"ids only in warehouse: {report['extra']} {report['extra_ids']}",
             f"ids only in source: {report['missing']} {report['missing_ids']}",
             f"ids appearing twice in warehouse: {report['duplicates']} {report['duplicate_ids']}",
             f"columns absent from warehouse: {report['missing_columns'] or 'none'}"]
    for c in report["columns"]:
        if c["differing"] and c["column"] not in report["missing_columns"]:
            items.append(f"column {c['column']}: {c['differing']} rows differ, "
                         f"{c['to_null']} of them are NULL in the warehouse")
    items += [f"sync log {line}" for line in log[1:]]
    return [{"id": f"E{n}", "text": t} for n, t in enumerate(items, 1)]
