"""T-SQL to Postgres rewrite for the constructs the scan lists, plus PCI scope reduction."""

from __future__ import annotations

import re

from strangler.samples import SCHEMA


def translate(sql: str) -> tuple[str, list[str]]:
    notes: list[str] = []

    def rule(rx: str, repl: str, note: str, flags: int = re.I) -> None:
        nonlocal sql
        new = re.sub(rx, repl, sql, flags=flags)
        if new != sql:
            notes.append(note)
            sql = new

    top = re.search(r"\bSELECT\s+TOP\s+(\d+)", sql, re.I)
    rule(r"\bSELECT\s+TOP\s+\d+", "SELECT", "TOP n became LIMIT n")
    rule(r"\s+WITH\s*\(\s*NOLOCK\s*\)", "", "WITH (NOLOCK) dropped: Postgres readers never block on writers")
    rule(r"\bISNULL\s*\(", "COALESCE(", "ISNULL became COALESCE")
    rule(r"\bGETDATE\s*\(\s*\)", "now()", "GETDATE() became now()")
    rule(r"\bdbo\.", "", "dbo. prefix removed")
    if top:
        sql = f"{sql} LIMIT {top.group(1)}"
    return sql, notes


def pci_columns(table: str) -> set[str]:
    return {c for c, k in SCHEMA.get(table, {}).items() if k == "PCI"}


def reduce_pci_scope(sql: str, params: list[str]) -> tuple[str, list[str], list[str]]:
    """Drop card columns from an INSERT and bind a processor token instead. Returns (sql, params, dropped)."""
    m = re.match(r"(INSERT INTO\s+(\w+)\s*)\(([^)]*)\)\s*VALUES\s*\((.*)\)\s*(.*)$", sql, re.I | re.S)
    if not m:
        raise ValueError("only INSERT statements can be reduced automatically")
    head, table, cols, vals, tail = m.groups()
    cols_l = [c.strip() for c in cols.split(",")]
    vals_l = [v.strip() for v in vals.split(",")]
    if len(cols_l) != len(vals_l):
        raise ValueError("column and value lists differ in length")
    pci = pci_columns(table.lower())
    keep = [i for i, c in enumerate(cols_l) if c.lower() not in pci]
    dropped = [cols_l[i] for i in range(len(cols_l)) if i not in keep]
    new_params: list[str] = []
    new_vals: list[str] = []
    for i in keep:
        v = vals_l[i]
        if re.fullmatch(r"\$\d+", v):
            new_params.append(params[int(v[1:]) - 1])
            v = f"${len(new_params)}"
        new_vals.append(v)
    new_params.append("token")
    new_vals.append(f"${len(new_params)}")
    new_cols = [cols_l[i] for i in keep] + ["card_token"]
    return f"{head}({', '.join(new_cols)}) VALUES ({', '.join(new_vals)}) {tail}".strip(), new_params, dropped
