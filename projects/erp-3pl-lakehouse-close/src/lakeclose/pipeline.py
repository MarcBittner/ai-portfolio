"""Bronze, silver and gold as real Delta Lake tables, written with delta-rs."""

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
from deltalake import DeltaTable, QueryBuilder, write_deltalake

from . import feeds, rules

SQL = Path(__file__).parent / "sql"
TEXT, INT = pa.string(), pa.int64()


def _schema(*text, ints=()):
    return pa.schema([(n, TEXT) for n in text] + [(n, INT) for n in ints])


SILVER = {
    "erp": _schema("order_no", "item_code", "store_code", "order_date", "updated_at", "op", ints=["cases"]),
    "wms": _schema("shipment_id", "wms_code", "order_no", "updated_at", "op", ints=["cases"]),
    "pos": _schema("store_code", "upc", "week", "updated_at", "op", ints=["units"]),
    "stores": _schema("store_code", "name", "region", "effective_from", "updated_at"),
    "crosswalk": _schema("source", "code", "sku", "updated_at"),
}
BRONZE = _schema("feed", "batch", "loaded_at", "payload")
QUARANTINE = _schema("feed", "row_key", "updated_at", "reason", "payload")
GOLD = ["dim_store", "order_recon", "sell_through"]


def key_of(feed, row):
    return "|".join(str(row.get(k)) for k in rules.KEYS[feed])


class Lake:
    def __init__(self, root):
        self.root = Path(root)
        self.reset()

    def path(self, layer, name):
        return str(self.root / layer / name)

    def reset(self):
        shutil.rmtree(self.root, ignore_errors=True)
        self.batches = []
        self.runs = []
        for name, schema in SILVER.items():
            DeltaTable.create(self.path("silver", name), schema)
        DeltaTable.create(self.path("bronze", "raw_rows"), BRONZE)
        DeltaTable.create(self.path("silver", "quarantine"), QUARANTINE)
        self.merge("crosswalk", feeds.feed_crosswalk())

    def merge(self, name, rows):
        """Upsert on the business key; only a newer updated_at changes a row, so replays are no-ops."""
        if not rows:
            return {"inserted": 0, "updated": 0}
        schema = SILVER[name]
        source = pa.Table.from_pylist([{f: r.get(f) for f in schema.names} for r in rows], schema=schema)
        on = " and ".join(f"t.{k} = s.{k}" for k in rules.KEYS[name])
        metrics = (
            DeltaTable(self.path("silver", name))
            .merge(source, on, source_alias="s", target_alias="t")
            .when_matched_update_all(predicate="s.updated_at > t.updated_at")
            .when_not_matched_insert_all()
            .execute()
        )
        return {"inserted": metrics["num_target_rows_inserted"], "updated": metrics["num_target_rows_updated"]}

    def load(self, batch):
        data = feeds.BATCHES[batch]()
        now = datetime.now(UTC).isoformat(timespec="seconds")
        raw = [{"feed": f, "batch": batch, "loaded_at": now, "payload": json.dumps(r)}
               for f, rows in data.items() for r in rows]
        write_deltalake(self.path("bronze", "raw_rows"), pa.Table.from_pylist(raw, schema=BRONZE),
                        mode="append")
        known = {r["row_key"] + r["updated_at"] for r in self.table("silver", "quarantine")}
        run = {"batch": batch, "replay": batch in self.batches, "feeds": []}
        for feed, rows in data.items():
            good, bad = rules.split(feed, rows)
            new_bad = [
                {"feed": feed, "row_key": key_of(feed, r), "updated_at": r["updated_at"], "reason": why,
                 "payload": json.dumps(r)}
                for r, why in bad if key_of(feed, r) + r["updated_at"] not in known
            ]
            if new_bad:
                write_deltalake(self.path("silver", "quarantine"),
                                pa.Table.from_pylist(new_bad, schema=QUARANTINE), mode="append")
            run["feeds"].append({"feed": feed, "read": len(rows), "rejected": len(bad),
                                 **self.merge(feed, good)})
        self.batches.append(batch)
        self.runs.append(run)
        self.build_gold()
        return run

    def map_code(self, code, sku):
        if sku not in feeds.SKUS:
            raise ValueError("unknown SKU")
        if code not in self.unmapped():
            raise ValueError("that code is not waiting for a mapping")
        now = datetime.now(UTC).isoformat(timespec="seconds")
        self.merge("crosswalk", [{"source": "wms", "code": code, "sku": sku, "updated_at": now}])
        self.build_gold()

    def table(self, layer, name):
        path = self.path(layer, name)
        if not DeltaTable.is_deltatable(path):
            return []
        return DeltaTable(path).to_pyarrow_table(engine="datafusion").to_pylist()

    def build_gold(self):
        if not self.batches:
            return
        query = QueryBuilder()
        for name in SILVER:
            query.register(name, DeltaTable(self.path("silver", name)))
        for name in GOLD:
            sql = (SQL / f"{name}.sql").read_text()
            result = pa.table(query.execute(sql).read_all())
            result = result.cast(pa.schema(
                [(f.name, INT if pa.types.is_integer(f.type) else TEXT) for f in result.schema]))
            write_deltalake(self.path("gold", name), result, mode="overwrite", schema_mode="overwrite")
            query.register(name, DeltaTable(self.path("gold", name)))

    def unmapped(self):
        return sorted({r["sku"].split(":", 1)[1] for r in self.table("gold", "order_recon")
                       if r["sku"].startswith("unmapped:")})

    def open_quarantine(self):
        silver = {}
        for feed in ("erp", "wms", "pos"):
            for r in self.table("silver", feed):
                silver[(feed, key_of(feed, r))] = r["updated_at"]
        return [q for q in self.table("silver", "quarantine")
                if silver.get((q["feed"], q["row_key"]), "") < q["updated_at"]]

    def history(self):
        out = []
        for layer, name in [("bronze", "raw_rows")] + [("silver", n) for n in SILVER] + [
                ("gold", n) for n in GOLD]:
            path = self.path(layer, name)
            if not DeltaTable.is_deltatable(path):
                continue
            table = DeltaTable(path)
            last = next(iter(table.history(1)))
            metrics = last.get("operationMetrics") or {}
            out.append({
                "table": f"{layer}.{name}", "version": table.version(), "operation": last.get("operation"),
                "rows": table.to_pyarrow_table(engine="datafusion").num_rows,
                "inserted": metrics.get("num_target_rows_inserted"),
                "updated": metrics.get("num_target_rows_updated"),
            })
        return out

    def state(self):
        recon = self.table("gold", "order_recon")
        recon.sort(key=lambda r: (r["status"] == "matched", r["order_no"], r["sku"]))
        for r in recon:
            price = feeds.SKUS.get(r["sku"], (None, 27.0))[1]
            r["gap_dollars"] = abs(r["invoiced_cases"] - r["shipped_cases"]) * price
            if r["status"] == "unmapped item code":
                r["gap_dollars"] = max(r["invoiced_cases"], r["shipped_cases"]) * price
        sell = self.table("gold", "sell_through")
        sell.sort(key=lambda r: (r["store_code"], r["sku"]))
        quarantined = self.open_quarantine()
        unmapped = self.unmapped()
        off = [r for r in recon if r["status"] != "matched"]
        loaded = bool(self.batches)
        checks = [
            {"name": "Files from ERP, 3PL, retailers and store master have arrived", "ok": loaded,
             "detail": f"{len(self.batches)} load(s)" if loaded else "nothing loaded"},
            {"name": "No rows waiting in quarantine", "ok": loaded and not quarantined,
             "detail": f"{len(quarantined)} row(s)"},
            {"name": "Every item code maps to a product", "ok": loaded and not unmapped,
             "detail": ", ".join(unmapped) or "all mapped"},
            {"name": "Cases invoiced equal cases shipped", "ok": loaded and not off,
             "detail": f"{len(off)} order line(s) differ"},
        ]
        cans_shipped = sum(r["cans_shipped"] for r in sell)
        return {
            "status": "ready" if all(c["ok"] for c in checks) else ("held" if loaded else "empty"),
            "checks": checks,
            "finance": sum(r["invoiced_cases"] * feeds.SKUS.get(r["sku"], (None, 27.0))[1] for r in recon),
            "supply": sum(r["shipped_cases"] for r in recon),
            "commercial": round(100 * sum(r["cans_sold"] for r in sell) / cans_shipped, 1)
            if cans_shipped else None,
            "gap": sum(r["gap_dollars"] for r in off),
            "recon": recon,
            "sell_through": sell,
            "stores": sorted(self.table("gold", "dim_store"),
                             key=lambda r: (r["store_code"], r["valid_from"])),
            "quarantine": quarantined,
            "unmapped": unmapped,
            "skus": {k: v[0] for k, v in feeds.SKUS.items()},
            "runs": self.runs,
            "tables": self.history(),
            "sql": (SQL / "order_recon.sql").read_text(),
        }
