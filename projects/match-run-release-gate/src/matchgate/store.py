"""The published master table is an Apache Iceberg table: each publish is a snapshot, rollback moves the pointer back."""

from __future__ import annotations

import tempfile

import pyarrow as pa
from pyiceberg.catalog.sql import SqlCatalog

SCHEMA = pa.schema(
    [("canonical_id", pa.string()), ("field", pa.string()), ("value", pa.string()), ("source", pa.string()),
     ("record_id", pa.string())]
)


class MasterTable:
    def __init__(self) -> None:
        # A new folder per process, so a restarted container starts from a clean catalog.
        root = tempfile.mkdtemp(prefix="matchgate-")
        catalog = SqlCatalog("local", uri=f"sqlite:///{root}/catalog.db", warehouse=f"file://{root}")
        catalog.create_namespace("mastering")
        self.table = catalog.create_table("mastering.golden_records", schema=SCHEMA)

    def write(self, winners: list[dict]) -> int:
        rows = [{n: w[n] for n in SCHEMA.names} for w in winners]
        self.table.overwrite(pa.Table.from_pylist(rows, schema=SCHEMA))
        return self.table.current_snapshot().snapshot_id

    def rollback(self, snapshot_id: int) -> None:
        self.table.manage_snapshots().rollback_to_snapshot(snapshot_id).commit()
        self.table.refresh()

    def read(self) -> list[dict]:
        return self.table.scan().to_arrow().to_pylist()

    def current_snapshot(self) -> int:
        return self.table.current_snapshot().snapshot_id
