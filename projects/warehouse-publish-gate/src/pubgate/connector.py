"""Custom change-data-capture connector: contract check, then an idempotent merge keyed on row id and log position."""

import json

from .source import COLUMNS, Source

TYPES = {
    "id": "bigint", "post_id": "bigint", "campaign_id": "bigint", "creator_id": "bigint", "impressions": "bigint",
    "engagements": "bigint", "amount_usd": "double", "budget_usd": "double", "payout_usd": "double",
}
MAPPINGS = {("orders", "amount_cents"): ("amount_usd", lambda v: None if v is None else v / 100)}

MERGE_SQL = """merge into raw.{table} as t
using incoming_{table} as s on t.id = s.id
when matched and s._lsn > t._lsn and s._deleted then delete
when matched and s._lsn > t._lsn then update set {updates}
when not matched and not s._deleted then insert ({cols}) values ({vals})"""


def merge_sql(table: str) -> str:
    cols = COLUMNS[table] + ["_lsn"]
    return MERGE_SQL.format(table=table, updates=", ".join(f"{c} = s.{c}" for c in cols if c != "id"),
                            cols=", ".join(cols), vals=", ".join(f"s.{c}" for c in cols))


class Connector:
    def __init__(self, source: Source, warehouse):
        self.source, self.wh = source, warehouse
        self.watermark = {t: 0 for t in COLUMNS}
        self.mapped: set[tuple[str, str]] = set()
        self.tombstone: dict[tuple[str, int], int] = {}
        self.last_batch: dict[str, list] = {}
        self.held: dict[str, str] = {}
        wh = warehouse
        wh.execute("create schema if not exists raw")
        for table, cols in COLUMNS.items():
            typed = ", ".join(f"{c} {TYPES.get(c, 'varchar')}" for c in cols)
            wh.execute(f"create table raw.{table} ({typed}, _lsn bigint)")

    def _translate(self, table: str, row: dict) -> dict:
        for (t, old), (new, fn) in MAPPINGS.items():
            if t == table and (t, old) in self.mapped and old in row:
                row[new] = fn(row.pop(old))
        return row

    def apply(self, table: str, batch: list) -> dict:
        """Merge one batch. Replaying a batch changes nothing."""
        latest = {}
        for lsn, op, pk, payload, _at in batch:
            row = self._translate(table, json.loads(payload))
            extra, missing = set(row) - set(COLUMNS[table]), set(COLUMNS[table]) - set(row)
            if extra or missing:
                self.held[table] = (f"Contract broken on {table}: missing {', '.join(sorted(missing)) or 'nothing'};"
                                    f" unexpected {', '.join(sorted(extra)) or 'nothing'}")
                return {"table": table, "read": len(batch), "merged": 0, "held": self.held[table]}
            latest[pk] = (lsn, op, row)
        self.held.pop(table, None)
        merged = 0
        for pk, (lsn, op, row) in latest.items():
            seen = self.wh.execute(f"select _lsn from raw.{table} where id = ?", [pk]).fetchone()
            seen_lsn = seen[0] if seen else self.tombstone.get((table, pk), 0)
            if lsn <= seen_lsn:
                continue
            self.wh.execute(f"delete from raw.{table} where id = ?", [pk])
            if op == "delete":
                self.tombstone[(table, pk)] = lsn
            else:
                values = [row[c] for c in COLUMNS[table]] + [lsn]
                self.wh.execute(f"insert into raw.{table} values ({', '.join('?' * len(values))})", values)
            merged += 1
        return {"table": table, "read": len(batch), "merged": merged, "held": None}

    def sync(self) -> list[dict]:
        results = []
        for table in COLUMNS:
            batch = self.source.changes(table, self.watermark[table])
            if not batch:
                continue
            self.wh.execute("begin")
            result = self.apply(table, batch)
            self.wh.execute("commit")
            if not result["held"]:
                self.watermark[table] = batch[-1][0]
                self.last_batch[table] = batch
            results.append(result)
        return results

    def replay(self) -> list[dict]:
        return [self.apply(table, batch) for table, batch in self.last_batch.items()]
