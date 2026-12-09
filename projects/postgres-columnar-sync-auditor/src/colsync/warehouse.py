"""Append-only Parquet deltas plus a manifest of snapshots, merged on read by DuckDB."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from .decode import UNCHANGED, Change

INT_COLUMNS = ("id", "customer_id", "amount_cents", "discount_cents")
BASE_COLUMNS = ("id", "customer_id", "status", "region", "amount_cents", "note")


class Loader:
    """The four flags are the defects the demo can switch on; all False is the correct loader."""

    def __init__(self, root: Path, *, skip_deletes=False, append_inserts=False,
                 null_unchanged=False, pinned_columns=False):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.skip_deletes = skip_deletes
        self.append_inserts = append_inserts
        self.null_unchanged = null_unchanged
        self.pinned_columns = pinned_columns
        self.columns: list[str] = list(BASE_COLUMNS)
        self.files: list[str] = []
        self.snapshots: list[dict] = []
        self.watermark = 0
        self.seq = 0
        self.latest: dict[int, dict] = {}
        self.log: list[str] = []

    def _write(self, rows: list[dict]) -> str:
        schema = pa.schema(
            [(c, pa.int64() if c in INT_COLUMNS else pa.string()) for c in self.columns]
            + [("_op", pa.string()), ("_seq", pa.int64())])
        name = f"delta-{len(self.files):04d}.parquet"
        pq.write_table(pa.Table.from_pylist(rows, schema=schema), self.root / name,
                       compression="zstd")
        self.files.append(name)
        return name

    def _commit(self, kind: str, rows: list[dict]) -> None:
        name = self._write(rows) if rows else None
        self.snapshots.append({"id": len(self.snapshots) + 1, "kind": kind, "file": name,
                               "rows": len(rows), "watermark": self.watermark})
        (self.root / "manifest.json").write_text(
            json.dumps({"files": self.files, "snapshots": self.snapshots}, indent=1))

    def _row(self, values: dict, op: str) -> dict:
        self.seq += 1
        return {**{c: values.get(c) for c in self.columns}, "_op": op, "_seq": self.seq}

    def snapshot(self, rows: list[dict], watermark: int) -> None:
        self.latest = {r["id"]: dict(r) for r in rows}
        self.watermark = watermark
        self.columns += [c for c in (rows[0] if rows else {}) if c not in self.columns]
        self._commit("initial copy", [self._row(r, "I") for r in rows])
        self.log.append(f"initial copy: {len(rows)} rows")

    def apply(self, changes: list[Change]) -> None:
        out, skipped, deletes, carried = [], 0, 0, 0
        top = self.watermark
        for ch in changes:
            # The watermark makes redelivery harmless; the append path forgets to check it.
            if ch.lsn <= self.watermark and not self.append_inserts:
                skipped += 1
                continue
            top = max(top, ch.lsn)
            key = ch.values["id"]
            if ch.op == "D":
                deletes += 1
                if not self.skip_deletes:
                    self.latest.pop(key, None)
                    out.append(self._row({"id": key}, "D"))
                continue
            if not self.pinned_columns:
                self.columns += [c for c in ch.values if c not in self.columns]
            values = dict(ch.values)
            for col, val in values.items():
                if val is UNCHANGED:
                    carried += 1
                    values[col] = (None if self.null_unchanged
                                   else self.latest.get(key, {}).get(col))
            self.latest[key] = {**self.latest.get(key, {}), **values}
            op = "A" if self.append_inserts and ch.op == "I" else "U"
            out.append(self._row(self.latest[key], op))
        self.watermark = top
        self._commit("change batch", out)
        self.log.append(
            f"batch: {len(changes)} changes received, {len(out)} rows written, "
            f"{skipped} skipped as already applied, {deletes} deletes seen, "
            f"{carried} unchanged large values")

    def connect(self) -> duckdb.DuckDBPyConnection:
        """In-memory DuckDB holding the current rows as table `orders`, file access switched off."""
        con = duckdb.connect()
        paths = [str(self.root / f) for f in self.files]
        cols = ", ".join(self.columns)
        con.execute(f"""
            CREATE TABLE orders AS
            WITH d AS (SELECT * FROM read_parquet({paths!r}, union_by_name=true)),
            keyed AS (
              SELECT *, row_number() OVER (PARTITION BY id ORDER BY _seq DESC) AS rn
              FROM d WHERE _op <> 'A')
            SELECT {cols} FROM keyed WHERE rn = 1 AND _op <> 'D'
            UNION ALL
            SELECT {cols} FROM d WHERE _op = 'A'
              AND NOT EXISTS (SELECT 1 FROM d x WHERE x.id = d.id AND x._op IN ('U', 'D'))
        """)
        con.execute("SET enable_external_access = false")
        con.execute("SET lock_configuration = true")
        return con

    def rows(self) -> list[dict]:
        con = self.connect()
        cur = con.execute("SELECT * FROM orders ORDER BY id")
        names = [d[0] for d in cur.description]
        out = [dict(zip(names, r, strict=True)) for r in cur.fetchall()]
        con.close()
        return out

    def column_bytes(self) -> dict[str, int]:
        """Compressed bytes per column of the compacted table, read from the Parquet footer."""
        con = self.connect()
        table = con.execute("SELECT * FROM orders ORDER BY id").to_arrow_table()
        con.close()
        path = self.root / "compacted.parquet"
        pq.write_table(table, path, compression="zstd")
        group = pq.ParquetFile(path).metadata
        sizes = {c: 0 for c in table.column_names}
        for g in range(group.num_row_groups):
            for i, name in enumerate(table.column_names):
                sizes[name] += group.row_group(g).column(i).total_compressed_size
        return sizes
