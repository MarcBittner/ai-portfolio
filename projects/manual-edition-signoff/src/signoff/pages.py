"""The manual as a Delta table, one table version per edition, so an index can be rebuilt exactly."""

import hashlib
import json

from arro3.core import Table
from deltalake import DeltaTable, QueryBuilder, write_deltalake

from .manual import EDITIONS, pages

VERSION = {edition: number for number, edition in enumerate(EDITIONS)}
COLUMNS = ("page", "key", "section", "title", "procedure", "text", "warnings")


def write(path):
    for edition in EDITIONS:
        rows = pages(edition)
        write_deltalake(path, Table.from_pydict({c: _column(rows, c) for c in COLUMNS}), mode="overwrite")


def _column(rows, name):
    from arro3.core import Array, DataType
    return Array([r[name] for r in rows], type=DataType.int64() if name == "page" else DataType.utf8())


def read(path, edition):
    query = QueryBuilder().register("pages", DeltaTable(str(path), version=VERSION[edition]))
    table = query.execute(f"select {', '.join(COLUMNS)} from pages order by page").read_all()
    values = {c: table[c].to_pylist() for c in COLUMNS}
    return [{c: values[c][i] for c in COLUMNS} for i in range(table.num_rows)]


def fingerprint(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:12]
