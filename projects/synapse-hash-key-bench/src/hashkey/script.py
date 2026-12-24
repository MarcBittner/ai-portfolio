"""The T-SQL that moves a table to its new design, checks it and swaps the names."""
from __future__ import annotations

from .model import COLUMNSTORE_ROWS, Design
from .sample import TABLES
from .warehouse import row_count


def rebuild(table: str, design: Design, used: set[str], lost: int = 0) -> str:
    t = TABLES[table]
    fixed = t.numeric_text if design.fixed else ()
    columns = []
    for c in t.columns:
        if c.name in fixed:
            columns += [f"TRY_CAST({c.name} AS BIGINT) AS {c.name}", f"{c.name} AS {c.name}_text"]
        else:
            columns.append(c.name)
    if row_count(table) >= COLUMNSTORE_ROWS:
        index = "CLUSTERED COLUMNSTORE INDEX"
        why = "enough rows to fill a row group of one million in each distribution"
    elif design.kind == "REPLICATE" and t.key:
        index = f"CLUSTERED INDEX ({t.key})"
        why = "a small copied table that is looked up by its key"
    else:
        index = "HEAP" if row_count(table) < COLUMNSTORE_ROWS / 10 else "CLUSTERED COLUMNSTORE INDEX"
        why = "small table" if index == "HEAP" else "under 60 million rows, so row groups stay below one million; still far smaller to scan than a heap"
    out = [f"-- {table}: {design.label()}", f"-- Index: {why}.",
           "-- Stop the loads of this table first. The new table has no GRANTs, constraints or extra indexes: add yours before the swap."]
    if fixed:
        out.append(f"-- {lost:,} values of {', '.join(fixed)} are not numbers. They become NULL and stay readable in {fixed[0]}_text.")
    out += [
        f"CREATE TABLE dbo.{table}_new",
        f"WITH (DISTRIBUTION = {Design(design.kind, design.column).label()}, {index})",
        "AS SELECT",
        "    " + ",\n    ".join(columns),
        f"FROM dbo.{table};",
        "",
        *(f"CREATE STATISTICS st_{table}_{c} ON dbo.{table}_new ({c});" for c in sorted(used)),
        "",
        "-- Swap only when the row counts agree. An update made meanwhile would not show in the count, so keep loads stopped.",
        "DECLARE @old BIGINT, @new BIGINT;",
        f"SET @old = (SELECT COUNT_BIG(*) FROM dbo.{table});",
        f"SET @new = (SELECT COUNT_BIG(*) FROM dbo.{table}_new);",
        "IF @old = @new",
        "BEGIN",
        f"    RENAME OBJECT dbo.{table} TO {table}_old;",
        f"    RENAME OBJECT dbo.{table}_new TO {table};",
        "END",
        "ELSE",
        f"    THROW 50001, '{table}: row counts differ, nothing was swapped', 1;",
        "GO",
        "",
        f"-- Undo: RENAME OBJECT dbo.{table} TO {table}_new; RENAME OBJECT dbo.{table}_old TO {table};",
    ]
    return "\n".join(out)
