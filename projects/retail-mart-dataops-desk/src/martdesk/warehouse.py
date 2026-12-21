"""Embedded SQL warehouse: raw loads, dbt-style models, tests, policy, extract and cost."""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3

from . import domain

MODEL_BY_NAME = {m["name"]: m for m in domain.MODELS}
MODEL_ORDER = [m["name"] for m in domain.MODELS]
DELIVERED_FIELDS = [
    "client_id", "store_id", "region", "scan_count", "compliance_rate_pct",
    "out_of_stock_scans", "open_issues", "report_views",
]


def mask_value(value: object) -> object:
    if not isinstance(value, str) or "@" not in value:
        return "***" if value is not None else value
    local, _, host = value.partition("@")
    return f"{local[:1]}***@{host}"


def _canon_checksum(rows: list[dict]) -> str:
    blob = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def dependency_closure(names: list[str]) -> tuple[list[str], list[str]]:
    seen: list[str] = []
    stack = list(names)
    while stack:
        name = stack.pop()
        if name in seen:
            continue
        seen.append(name)
        model = MODEL_BY_NAME.get(name)
        if model:
            stack.extend(model["depends_on"])
    models = [n for n in MODEL_ORDER if n in seen]
    raws = sorted(n for n in seen if n not in MODEL_BY_NAME)
    return models, raws


class Warehouse:
    def __init__(self, drift: bool = False) -> None:
        self.drift = drift
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.ingest_counts: dict[str, int] = {}
        self.quarantined: list[dict] = []
        self.model_rows: dict[str, int] = {}
        self.tests_before: list[dict] = []
        self.tests_after: list[dict] = []
        self._load()

    def close(self) -> None:
        self.conn.close()

    # --- load ---------------------------------------------------------------

    def _load(self) -> None:
        for name, ddl in domain.RAW_DDL.items():
            self.conn.execute(f"CREATE TABLE {name} ({ddl})")
        self.conn.execute(f"CREATE TABLE quarantine_inbound_feed ({domain.QUARANTINE_DDL})")
        data = domain.fixture(self.drift)
        for name, cols in domain.RAW_COLUMNS.items():
            rows = data[name]
            self.ingest_counts[name] = len(rows)
            marks = ", ".join("?" for _ in cols)
            self.conn.executemany(
                f"INSERT INTO {name} ({', '.join(cols)}) VALUES ({marks})", rows
            )
        self.conn.commit()
        self._build_models()
        self.tests_before = self.run_tests()
        if any(t["status"] == "fail" for t in self.tests_before):
            self._quarantine_planogram_feed()
            self._build_models()
            self.tests_after = self.run_tests()
        else:
            self.tests_after = [dict(t) for t in self.tests_before]

    def _quarantine_planogram_feed(self) -> None:
        row = self.conn.execute(
            "SELECT feed_batch_id FROM raw_inbound_planogram_feed "
            "ORDER BY effective_from DESC, feed_batch_id DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return
        latest = row[0]
        active = {
            r[0] for r in self.conn.execute(
                "SELECT product_id FROM raw_gcs_products WHERE active = 1"
            )
        }
        rows = self.conn.execute(
            "SELECT rowid, * FROM raw_inbound_planogram_feed WHERE feed_batch_id = ? "
            "ORDER BY rowid", (latest,),
        ).fetchall()
        seen: set[tuple[str, str]] = set()
        for r in rows:
            store, slot, product = r["store_id"], r["shelf_slot"], r["product_id"]
            expected = r["expected_facings"]
            reason = ""
            if product not in active:
                reason = f"unknown product_id {product}"
            elif expected is None or int(expected) < 1:
                reason = f"expected_facings must be >= 1, got {expected}"
            elif (store, slot) in seen:
                reason = f"duplicate store/slot ({store}, {slot}) in batch {latest}"
            if not reason:
                seen.add((store, slot))
                continue
            self.conn.execute(
                "INSERT INTO quarantine_inbound_feed (feed_batch_id, store_id, shelf_slot, "
                "product_id, expected_facings, effective_from, reason) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (r["feed_batch_id"], store, slot, product, expected, r["effective_from"], reason),
            )
            self.conn.execute("DELETE FROM raw_inbound_planogram_feed WHERE rowid = ?", (r["rowid"],))
            self.quarantined.append({
                "batch_id": r["feed_batch_id"], "store_id": store, "shelf_slot": slot,
                "product_id": product, "reason": reason,
            })
        if self.quarantined:
            self.conn.execute(
                "UPDATE feed_registry SET status = 'quarantined_rows_held' WHERE batch_id = ?",
                (latest,),
            )
        self.conn.commit()

    # --- models -------------------------------------------------------------

    def _build_models(self) -> None:
        for model in domain.MODELS:
            name = model["name"]
            self.conn.execute(f"DROP TABLE IF EXISTS {name}")
            self.conn.execute(f"CREATE TABLE {name} AS {model['sql']}")
            self.model_rows[name] = self.conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        self.conn.commit()

    def build_summary(self) -> dict:
        total_bytes = 0
        for model in domain.MODELS:
            for dep in model["depends_on"]:
                total_bytes += domain.STORAGE_BYTES.get(dep, 0)
        cost = total_bytes / domain.TIB * domain.RATE_USD_PER_TIB
        return {
            "models": len(domain.MODELS),
            "bytes": total_bytes,
            "mb": round(total_bytes / 1e6, 1),
            "cost_usd": round(cost, 6),
        }

    # --- tests --------------------------------------------------------------

    def run_tests(self) -> list[dict]:
        out = []
        for test in domain.TESTS:
            failures = self.conn.execute(test["sql"]).fetchone()[0]
            out.append({
                "id": test["id"], "kind": test["kind"], "model": test["model"],
                "target": test["target"], "description": test["description"],
                "status": "pass" if failures == 0 else "fail",
                "failing_rows": int(failures),
            })
        return out

    # --- access -------------------------------------------------------------

    def access_check(self, roles: dict, role: str, table: str) -> dict:
        cfg = roles.get(role)
        base = {"role": role, "table": table, "row_filter": None, "columns_masked": [],
                "total_rows": 0, "preview_rows": []}
        if cfg is None:
            return {**base, "decision": "denied", "reason": "unknown role"}
        if table not in cfg["allowed"]:
            return {**base, "decision": "denied", "reason": "table not granted to role"}
        columns = [r[1] for r in self.conn.execute(f"PRAGMA table_info({table})").fetchall()]
        row_filter = None
        if cfg.get("client_scope") and "client_id" in columns:
            rows = self.conn.execute(
                f"SELECT * FROM {table} WHERE client_id = ?", (cfg["client_scope"],)
            ).fetchall()
            row_filter = f"client_id = '{cfg['client_scope']}'"
        else:
            rows = self.conn.execute(f"SELECT * FROM {table}").fetchall()
        pii = domain.PII_COLUMNS.get(table, [])
        masked = pii if cfg.get("mask_pii", True) else []
        out_rows = []
        for r in rows:
            item = dict(r)
            for col in masked:
                if col in item:
                    item[col] = mask_value(item[col])
            out_rows.append(item)
        preview = out_rows[:2]
        return {**base, "decision": "allowed",
                "reason": "granted by role policy" + (" with client row filter" if row_filter else ""),
                "row_filter": row_filter, "columns_masked": list(masked),
                "total_rows": len(out_rows), "preview_rows": preview}

    # --- feeds and extracts -------------------------------------------------

    def registry(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT batch_id, feed_name, received_at, source_uri, row_count, checksum_sha256, "
            "status FROM feed_registry ORDER BY received_at, batch_id"
        ).fetchall()
        q_counts: dict[str, int] = {}
        for q in self.quarantined:
            q_counts[q["batch_id"]] = q_counts.get(q["batch_id"], 0) + 1
        out = []
        for r in rows:
            item = dict(r)
            item["quarantined_rows"] = q_counts.get(item["batch_id"], 0)
            out.append(item)
        return out

    def extract(self, client_id: str) -> dict:
        rows = [dict(r) for r in self.conn.execute(
            "SELECT client_id, store_id, region, scan_count, compliance_rate_pct, "
            "out_of_stock_scans, open_issues, report_views FROM mart_client_reporting "
            "WHERE client_id = ? ORDER BY store_id", (client_id,)).fetchall()]
        latest_row = self.conn.execute(
            "SELECT feed_batch_id FROM raw_inbound_planogram_feed "
            "ORDER BY effective_from DESC, feed_batch_id DESC LIMIT 1"
        ).fetchone()
        latest = latest_row[0] if latest_row else ""
        batches = [dict(r) for r in self.conn.execute(
            "SELECT batch_id, feed_name, received_at, row_count, checksum_sha256, status "
            "FROM feed_registry WHERE batch_id = ? OR feed_name = 'product_catalog' "
            "ORDER BY feed_name", (latest,)).fetchall()]
        batch_ids = [b["batch_id"] for b in batches]
        models, raws = dependency_closure(["mart_client_reporting"])
        for row in rows:
            scan_ids = [r[0] for r in self.conn.execute(
                "SELECT scan_id FROM fct_shelf_scans WHERE store_id = ? ORDER BY scan_id",
                (row["store_id"],)).fetchall()]
            row["trace"] = {
                "scan_count": len(scan_ids),
                "sample_scan_ids": scan_ids[:3],
                "source_batch_ids": list(batch_ids),
                "models": list(models),
            }
        delivered = [{k: r[k] for k in DELIVERED_FIELDS} for r in rows]
        return {
            "extract_id": f"ext-{client_id}-20261219",
            "client_id": client_id,
            "client_name": domain.CLIENTS.get(client_id, client_id),
            "format": "CSV reporting extract + JSON data-sharing view (client-scoped)",
            "generated_at": "2026-12-19T06:30:00Z",
            "row_count": len(rows),
            "sha256": _canon_checksum(delivered),
            "models": [{"name": n, "version": MODEL_BY_NAME[n]["version"]} for n in models],
            "raw_sources": raws,
            "batches": batches,
            "rows": rows,
        }

    # --- metrics ------------------------------------------------------------

    def metric_values(self) -> dict:
        values: dict[str, float] = {}
        for metric in domain.METRICS:
            value = self.conn.execute(metric["sql"]).fetchone()[0]
            values[metric["id"]] = value
        return values

    def metric_lineage(self, source: str) -> list[str]:
        models, raws = dependency_closure([source])
        return models or raws


def estimate_queries(queries: list[dict], build: dict) -> dict:
    out = []
    model_cost_per_build = build["bytes"] / domain.TIB * domain.RATE_USD_PER_TIB
    model_monthly = math.fsum([model_cost_per_build * domain.MODEL_BUILDS_PER_DAY * 30])
    monthly_with_terms: list[float] = [model_monthly]
    monthly_without_terms: list[float] = [model_monthly]
    blocked = 0
    for q in queries:
        full_bytes = domain.STORAGE_BYTES[q["table"]]
        scanned = int(full_bytes * q["scan_fraction"])
        cost = scanned / domain.TIB * domain.RATE_USD_PER_TIB
        allowed = scanned <= domain.PER_QUERY_CAP_BYTES
        entry = {
            "id": q["id"], "title": q["title"], "table": q["table"], "sql": q["sql"],
            "partition_filter": q["partition_filter"], "runs_per_day": q["runs_per_day"],
            "scanned_bytes": scanned, "scanned_mb": round(scanned / 1e6, 1),
            "cost_usd": round(cost, 6), "decision": "allow" if allowed else "block",
            "reason": "inside the per-query scan cap" if allowed else "scan exceeds the per-query cap",
            "rewrite": None,
        }
        effective = cost
        if not allowed:
            blocked += 1
            effective = 0.0
            if q.get("suggested_filter"):
                new_bytes = int(full_bytes * q["suggested_fraction"])
                new_cost = new_bytes / domain.TIB * domain.RATE_USD_PER_TIB
                effective = new_cost
                entry["rewrite"] = {
                    "suggested_filter": q["suggested_filter"],
                    "scanned_mb": round(new_bytes / 1e6, 1),
                    "cost_usd": round(new_cost, 6),
                    "within_cap": new_bytes <= domain.PER_QUERY_CAP_BYTES,
                    "savings_per_run_usd": round(cost - new_cost, 6),
                    "savings_per_day_usd": round((cost - new_cost) * q["runs_per_day"], 6),
                    "savings_per_month_usd": round(
                        (cost - new_cost) * q["runs_per_day"] * 30, 2),
                }
        monthly_with_terms.append(effective * q["runs_per_day"] * 30)
        monthly_without_terms.append(cost * q["runs_per_day"] * 30)
        out.append(entry)
    monthly_with = math.fsum(monthly_with_terms)
    monthly_without = math.fsum(monthly_without_terms)
    return {
        "queries": out,
        "blocked": blocked,
        "budget_usd": domain.MONTHLY_BUDGET_USD,
        "per_query_cap_mb": round(domain.PER_QUERY_CAP_BYTES / 1e6, 1),
        "rate_usd_per_tib": domain.RATE_USD_PER_TIB,
        "model_builds_per_day": domain.MODEL_BUILDS_PER_DAY,
        "model_cost_monthly_usd": round(model_monthly, 2),
        "monthly_with_guard_usd": round(monthly_with, 2),
        "monthly_without_guard_usd": round(monthly_without, 2),
        "within_budget": monthly_with <= domain.MONTHLY_BUDGET_USD,
    }
