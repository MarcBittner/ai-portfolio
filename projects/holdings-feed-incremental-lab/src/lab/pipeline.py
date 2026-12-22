from __future__ import annotations

import threading
import time

import duckdb

from . import feeds

DDL = """
CREATE TABLE bronze (batch INT, ingested_at DOUBLE, as_of VARCHAR, portfolio VARCHAR, security_id VARCHAR,
                     quantity DOUBLE, price DOUBLE, source VARCHAR);
CREATE TABLE quarantine (batch INT, rule VARCHAR, portfolio VARCHAR, security_id VARCHAR, detail VARCHAR);
CREATE TABLE silver (portfolio VARCHAR, security_id VARCHAR, as_of VARCHAR, quantity DOUBLE, price DOUBLE,
                     market_value DOUBLE, row_hash VARCHAR, loaded_batch INT, PRIMARY KEY (portfolio, security_id));
CREATE TABLE gold_changes (batch INT, portfolio VARCHAR, security_id VARCHAR, change VARCHAR,
                           market_value DOUBLE, prior_value DOUBLE);
CREATE TABLE runs (batch INT, status VARCHAR, rows_in INT, rows_quarantined INT, duplicates INT,
                   inserted INT, updated INT, unchanged INT, scanned INT, gold_rows INT, note VARCHAR);
CREATE TABLE security_master (security_id VARCHAR PRIMARY KEY, name VARCHAR, asset_class VARCHAR, ref_price DOUBLE);
"""

class Pipeline:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.db = duckdb.connect(":memory:")
        self.db.execute(DDL)
        for sec, (name, cls, px) in feeds.SECURITIES.items():
            self.db.execute("INSERT INTO security_master VALUES (?,?,?,?)", [sec, name, cls, px])
        self.applied: set[int] = set()

    def run_batch(self, n: int, mode: str = "incremental") -> dict:
        with self.lock:
            rows = feeds.batch(n)
            replay = n in self.applied
            if not replay:
                now = time.time()
                for r in rows:
                    self.db.execute("INSERT INTO bronze VALUES (?,?,?,?,?,?,?,?)",
                                    [n, now, r["as_of"], r["portfolio"], r["security_id"],
                                     r["quantity"], r["price"], r["source"]])
            return self._transform(n, len(rows), replay, mode)

    def _transform(self, n: int, rows_in: int, replay: bool, mode: str) -> dict:
        db = self.db
        db.execute("CREATE OR REPLACE TEMP TABLE stage AS SELECT * FROM bronze WHERE batch = ?", [n])
        db.execute("""CREATE OR REPLACE TEMP TABLE checked AS
            SELECT s.*, CASE
              WHEN s.price IS NULL THEN 'missing_price'
              WHEN s.quantity < 0 THEN 'negative_quantity'
              WHEN m.security_id IS NULL THEN 'unknown_security'
              WHEN abs(s.price / m.ref_price - 1) > 0.25 THEN 'price_outlier' END AS bad
            FROM stage s LEFT JOIN security_master m USING (security_id)""")
        dups = db.execute("""SELECT coalesce(sum(c - 1), 0) FROM
            (SELECT count(*) c FROM checked GROUP BY portfolio, security_id, as_of, quantity, price) """).fetchone()[0]
        if not replay:
            db.execute("""INSERT INTO quarantine SELECT batch, bad, portfolio, security_id,
                CASE bad WHEN 'missing_price' THEN 'price is empty' WHEN 'negative_quantity' THEN 'quantity below zero'
                WHEN 'unknown_security' THEN 'not in security master' ELSE 'price more than 25% from reference' END
                FROM checked WHERE bad IS NOT NULL""")
        db.execute("""CREATE OR REPLACE TEMP TABLE clean AS
            SELECT DISTINCT portfolio, security_id, as_of, quantity, price, quantity * price AS market_value,
                   md5(portfolio || security_id || quantity::VARCHAR || price::VARCHAR) AS row_hash
            FROM checked WHERE bad IS NULL""")
        if mode == "full":
            scanned = db.execute("SELECT count(*) FROM clean").fetchone()[0] + \
                db.execute("SELECT count(*) FROM silver").fetchone()[0]
            db.execute("CREATE OR REPLACE TEMP TABLE prior AS SELECT * FROM silver")
            db.execute("DELETE FROM silver")
            db.execute("""INSERT INTO silver SELECT portfolio, security_id, as_of, quantity, price, market_value,
                          row_hash, ? FROM clean""", [n])
            db.execute("""INSERT INTO silver SELECT p.portfolio, p.security_id, p.as_of, p.quantity, p.price,
                          p.market_value, p.row_hash, p.loaded_batch FROM prior p
                          WHERE NOT EXISTS (SELECT 1 FROM silver s WHERE s.portfolio = p.portfolio
                                            AND s.security_id = p.security_id)""")
        else:
            scanned = db.execute("SELECT count(*) FROM clean").fetchone()[0]
        if mode == "full":
            return self._finish_full(n, rows_in, dups, scanned, replay)
        db.execute("""CREATE OR REPLACE TEMP TABLE delta AS
            SELECT c.*, s.market_value AS prior_value,
              CASE WHEN s.portfolio IS NULL THEN 'insert' WHEN c.as_of < s.as_of THEN 'stale'
                   WHEN s.row_hash <> c.row_hash THEN 'update'
                   ELSE 'unchanged' END AS change
            FROM clean c LEFT JOIN silver s USING (portfolio, security_id)""")
        counts = dict(db.execute("SELECT change, count(*) FROM delta GROUP BY change").fetchall())
        db.execute("""INSERT INTO silver SELECT portfolio, security_id, as_of, quantity, price, market_value,
                      row_hash, ? FROM delta WHERE change IN ('insert', 'update')
                      ON CONFLICT (portfolio, security_id) DO UPDATE SET as_of = excluded.as_of,
                      quantity = excluded.quantity, price = excluded.price,
                      market_value = excluded.market_value, row_hash = excluded.row_hash,
                      loaded_batch = excluded.loaded_batch""", [n])
        db.execute("""UPDATE silver SET as_of = d.as_of FROM delta d WHERE d.change = 'unchanged'
                      AND silver.portfolio = d.portfolio AND silver.security_id = d.security_id""")
        gold = 0
        if not replay:
            db.execute("""INSERT INTO gold_changes SELECT ?, portfolio, security_id, change, market_value,
                          prior_value FROM delta WHERE change IN ('insert', 'update')""", [n])
            gold = counts.get("insert", 0) + counts.get("update", 0)
        bad = db.execute("SELECT count(*) FROM checked WHERE bad IS NOT NULL").fetchone()[0]
        self.applied.add(n)
        note = "replay: no new bronze rows, no new gold rows" if replay else "applied"
        stale = counts.get("stale", 0)
        if stale:
            note += f"; {stale} rows older than curated, skipped"
        out = {"batch": n, "status": "replay" if replay else "applied", "rows_in": rows_in,
               "rows_quarantined": bad, "duplicates": int(dups), "inserted": counts.get("insert", 0),
               "updated": counts.get("update", 0), "unchanged": counts.get("unchanged", 0) + stale,
               "scanned": scanned, "gold_rows": gold, "note": note}
        db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?)", list(out.values()))
        return out

    def _finish_full(self, n, rows_in, dups, scanned, replay):
        gold = self.db.execute("SELECT count(*) FROM silver WHERE loaded_batch = ?", [n]).fetchone()[0]
        bad = self.db.execute("SELECT count(*) FROM checked WHERE bad IS NOT NULL").fetchone()[0]
        self.applied.add(n)
        out = {"batch": n, "status": "full-refresh", "rows_in": rows_in, "rows_quarantined": bad,
               "duplicates": int(dups), "inserted": 0, "updated": 0, "unchanged": 0, "scanned": scanned,
               "gold_rows": gold, "note": "silver rebuilt from scratch"}
        self.db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?)", list(out.values()))
        return out

    def state(self) -> dict:
        q = self.db.execute
        def rows(sql):
            cur = q(sql)
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]
        return {
            "applied": sorted(self.applied),
            "runs": rows("SELECT * FROM runs ORDER BY rowid"),
            "silver_rows": q("SELECT count(*) FROM silver").fetchone()[0],
            "bronze_rows": q("SELECT count(*) FROM bronze").fetchone()[0],
            "quarantine": rows("SELECT * FROM quarantine ORDER BY rowid"),
            "gold": rows("SELECT * FROM gold_changes ORDER BY batch, portfolio, security_id"),
            "next_batch": next((b for b in (1, 2, 3) if b not in self.applied), None),
        }

    def lineage(self, portfolio: str, security_id: str) -> dict:
        q = self.db.execute
        def rows(sql, p):
            cur = q(sql, p)
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]
        k = [portfolio, security_id]
        return {
            "bronze": rows("SELECT batch, as_of, quantity, price FROM bronze WHERE portfolio=? AND security_id=? ORDER BY batch", k),
            "silver": rows("SELECT quantity, price, market_value, loaded_batch FROM silver WHERE portfolio=? AND security_id=?", k),
            "gold": rows("SELECT batch, change, market_value, prior_value FROM gold_changes WHERE portfolio=? AND security_id=? ORDER BY batch", k),
            "quarantine": rows("SELECT batch, rule, detail FROM quarantine WHERE portfolio=? AND security_id=? ORDER BY batch", k),
        }


def review(batches: tuple[int, ...] = (1, 2, 3)) -> dict:
    """Run the same batches under full refresh and under incremental load and compare."""
    out = {}
    finals = {}
    for mode in ("full", "incremental"):
        p = Pipeline()
        runs = [p.run_batch(n, mode) for n in batches]
        out[mode] = {"scanned_total": sum(r["scanned"] for r in runs), "per_batch": [r["scanned"] for r in runs]}
        finals[mode] = p.db.execute("SELECT portfolio, security_id, quantity, price FROM silver ORDER BY 1,2").fetchall()
    out["same_result"] = finals["full"] == finals["incremental"]
    full, inc = out["full"]["scanned_total"], out["incremental"]["scanned_total"]
    out["saving_pct"] = round(100 * (full - inc) / full) if full else 0
    out["recommendations"] = [
        "Keep the MERGE keyed on portfolio and security: a replayed batch changes nothing and adds no gold rows.",
        "Load by watermark (batch id) so each run reads only new bronze rows; reserve full refresh for backfills.",
        "Publish only changed rows to the gold layer so downstream consumers pull deltas, not the whole book.",
        "Quarantine failing rows with the rule name so data owners fix the feed instead of the pipeline.",
    ]
    return out
