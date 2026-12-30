"""Made-up mobile-app marketing data: day-partitioned Parquet measured once, then held in a locked-down DuckDB."""
import datetime as dt
import tempfile
import threading
from pathlib import Path

import duckdb

DAYS = 180
FIRST = dt.date(2026, 7, 1)
LAST = FIRST + dt.timedelta(days=DAYS - 1)
EVENTS_PER_DAY = 2000
SCALE = 20_000  # one made-up row stands for this many production rows

CAMPAIGNS = [(f"c{i:02d}", ["Northlight", "Orbitads", "Fernway"][i % 3], f"campaign {i:02d}") for i in range(1, 13)]
PARTITIONED = ("app_events", "ad_spend")

MAKE = {
    "app_events": f"""
      SELECT d * {EVENTS_PER_DAY} + n AS event_id,
             DATE '{FIRST}' + d::INTEGER AS dt,
             (DATE '{FIRST}' + d::INTEGER)::TIMESTAMP + to_seconds((hash(d, n, 1) % 86400)::BIGINT) AS event_ts,
             'u' || (hash(d, n, 2) % 90000) AS user_id,
             CASE WHEN hash(d, n, 3) % 10 < 2 THEN 'install' WHEN hash(d, n, 3) % 10 < 9 THEN 'lesson' ELSE 'purchase' END AS event,
             'c' || lpad((1 + hash(d, n, 4) % 12)::VARCHAR, 2, '0') AS campaign_id,
             ['DE','PL','US','BR','ES','MX','FR','TR'][1 + (hash(d, n, 5) % 8)::INTEGER] AS country,
             CASE WHEN hash(d, n, 3) % 10 >= 9 THEN round(1 + (hash(d, n, 6) % 3000) / 100.0, 2) ELSE 0 END AS revenue_usd,
             md5(concat(d, '-', n)) || md5(concat(n, '-', d)) AS raw_payload
      FROM range({DAYS}) a(d), range({EVENTS_PER_DAY}) b(n)""",
    "ad_spend": f"""
      SELECT DATE '{FIRST}' + d::INTEGER AS dt,
             'c' || lpad((c + 1)::VARCHAR, 2, '0') AS campaign_id,
             round(40 + (hash(d, c, 7) % 6000) / 100.0, 2) AS spend_usd,
             (200 + hash(d, c, 8) % 900)::BIGINT AS clicks
      FROM range({DAYS}) a(d), range(12) b(c)""",
}


class Warehouse:
    def __init__(self):
        self.lock = threading.Lock()
        self.con = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "220MB", "temp_directory": "", "autoinstall_known_extensions": False, "autoload_known_extensions": False})
        self.bytes: dict[str, dict[str, dict[dt.date, int]]] = {}
        self.schema: dict[str, dict[str, str]] = {}
        with tempfile.TemporaryDirectory() as tmp:
            for name, sql in MAKE.items():
                self.con.execute(f"CREATE TABLE {name} AS {sql}")
                out = Path(tmp) / name
                self.con.execute(f"COPY {name} TO '{out}' (FORMAT PARQUET, PARTITION_BY (dt), COMPRESSION 'snappy')")
                self.bytes[name] = self._measure(out)
        self.con.execute("CREATE TABLE campaigns (campaign_id VARCHAR, network VARCHAR, name VARCHAR)")
        self.con.executemany("INSERT INTO campaigns VALUES (?, ?, ?)", CAMPAIGNS)
        for name in (*PARTITIONED, "campaigns"):
            self.schema[name] = {r[0]: r[1] for r in self.con.execute(f"DESCRIBE {name}").fetchall()}
        self.days = [FIRST + dt.timedelta(days=i) for i in range(DAYS)]
        self.con.execute("SET enable_external_access=false")
        self.con.execute("SET lock_configuration=true")

    def _measure(self, out: Path) -> dict[str, dict[dt.date, int]]:
        sizes: dict[str, dict[dt.date, int]] = {}
        rows = self.con.execute(f"SELECT file_name, path_in_schema, sum(total_compressed_size) FROM parquet_metadata('{out}/*/*.parquet') GROUP BY 1, 2").fetchall()
        for file, column, size in rows:
            day = dt.date.fromisoformat(Path(file).parent.name.removeprefix("dt="))
            by_day = sizes.setdefault(column, {})
            by_day[day] = by_day.get(day, 0) + int(size)
        return sizes

    def run(self, sql: str, params: list | None = None, limit: int = 5001, seconds: float = 4.0):
        with self.lock:
            timer = threading.Timer(seconds, self.con.interrupt)
            timer.start()
            try:
                cur = self.con.execute(sql, params or [])
                return [d[0] for d in cur.description], cur.fetchmany(limit)
            except duckdb.InterruptException:
                raise ValueError(f"Stopped after {seconds:.0f} seconds. Narrow the query.") from None
            except duckdb.Error as e:
                raise ValueError(str(e).split("\n")[0][:300]) from None
            finally:
                timer.cancel()
