"""The two loads, both on Delta Lake tables."""

import arro3.core as ac
from deltalake import DeltaTable, QueryBuilder, write_deltalake

_TYPES = {
    "order_id": ac.DataType.int64(),
    "plant": ac.DataType.string(),
    "month": ac.DataType.string(),
    "product": ac.DataType.string(),
    "stage": ac.DataType.string(),
    "pieces": ac.DataType.int64(),
    "price_cents": ac.DataType.int64(),
    "change_seq": ac.DataType.int64(),
    "deleted": ac.DataType.bool(),
}
_SCHEMA = ac.Schema([ac.Field(name, kind) for name, kind in _TYPES.items()])


def _table(rows: list[dict]) -> ac.Table:
    columns = [ac.Array([r[name] for r in rows], type=kind) for name, kind in _TYPES.items()]
    return ac.Table.from_arrays(columns, schema=_SCHEMA)


def full_load(path: str, rows: list[dict]) -> int:
    """The old way: replace the whole table. Returns the rows in the files it wrote."""
    write_deltalake(path, _table(rows), mode="overwrite", partition_by=["plant", "month"])
    added = DeltaTable(path).get_add_actions(flatten=True)
    return sum(ac.Table(added)["num_records"].to_pylist())


def latest_per_order(changes: list[dict]) -> list[dict]:
    """One change per order, the one the order system made last, whenever it arrived."""
    latest: dict[int, dict] = {}
    for item in changes:
        held = latest.get(item["order_id"])
        if held is None or item["change_seq"] > held["change_seq"]:
            latest[item["order_id"]] = item
    return list(latest.values())


def merge_changes(path: str, changes: list[dict]) -> dict:
    """The new way. A deleted order stays as a marked row, so an older change cannot revive it."""
    return (
        DeltaTable(path)
        .merge(
            _table(latest_per_order(changes)),
            # plant and month never change for an order; naming them lets Delta skip other files.
            predicate="t.order_id = s.order_id AND t.plant = s.plant AND t.month = s.month",
            source_alias="s",
            target_alias="t",
        )
        .when_matched_update_all(predicate="s.change_seq > t.change_seq")
        .when_not_matched_insert_all()
        .execute()
    )


def read_rows(path: str) -> list[dict]:
    query = QueryBuilder().register("t", DeltaTable(path))
    result = query.execute("SELECT * FROM t ORDER BY order_id").read_all()
    columns = {name: result[name].to_pylist() for name in _TYPES}
    return [dict(zip(columns, values, strict=True)) for values in zip(*columns.values(), strict=True)]


def operations(path: str) -> list[str]:
    """The table's own history, oldest first."""
    entries = sorted(DeltaTable(path).history(), key=lambda e: e["version"])
    return [e["operation"] for e in entries]
