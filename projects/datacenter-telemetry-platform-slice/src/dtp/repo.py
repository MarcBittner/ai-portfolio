"""Every statement here carries tenant_id = ? and the value comes from the verified token only.

Isolation at the data layer: the Scope object is the sole way to reach a table, and
tests assert that every SQL string it can run filters on tenant_id.
"""

from __future__ import annotations

import sqlite3
import time

from . import data

RAW_MAX_WINDOW = 6 * 3600

SQL = {
    "assets": "SELECT id, parent_id, type, name, capacity_kw, schema_ver FROM asset WHERE tenant_id = ? ORDER BY id",
    "asset": "SELECT id, parent_id, type, name, capacity_kw, schema_ver FROM asset WHERE tenant_id = ? AND id = ?",
    "children": "SELECT id FROM asset WHERE tenant_id = ? AND parent_id = ? ORDER BY id",
    "points": "SELECT id, asset_id, metric, unit FROM point WHERE tenant_id = ? AND asset_id = ? ORDER BY id",
    "point": "SELECT id, asset_id, metric, unit FROM point WHERE tenant_id = ? AND id = ?",
    "raw": "SELECT ts, value FROM reading WHERE tenant_id = ? AND point_id = ? AND ts >= ? AND ts < ? ORDER BY ts",
    "rollup": "SELECT bucket, n, avg, min, max FROM rollup_1h WHERE tenant_id = ? AND point_id = ? AND bucket >= ? AND bucket < ? ORDER BY bucket",
    "latest": "SELECT ts, value FROM reading WHERE tenant_id = ? AND point_id = ? ORDER BY ts DESC LIMIT 1",
    "events": "SELECT id, ts, asset_id, severity, text FROM event WHERE tenant_id = ? ORDER BY ts",
    "hall_power": """SELECT p.asset_id, avg(r.value) FROM rollup_1h r JOIN point p ON p.tenant_id = r.tenant_id AND p.id = r.point_id
                     WHERE r.tenant_id = ? AND p.metric = 'power_kw' AND r.bucket >= ? AND r.bucket < ? GROUP BY p.asset_id""",
    "known_point": "SELECT unit FROM point WHERE tenant_id = ? AND id = ?",
    "put_reading": "INSERT OR IGNORE INTO reading(tenant_id, point_id, ts, value, quality) VALUES(?,?,?,?,?)",
    "put_dead": "INSERT INTO dead_letter(tenant_id, ts_received, reason, body) VALUES(?,?,?,?)",
    "dead": "SELECT ts_received, reason, body FROM dead_letter WHERE tenant_id = ? ORDER BY ts_received DESC LIMIT 50",
    "count_readings": "SELECT count(*) FROM reading WHERE tenant_id = ?",
}


class Scope:
    def __init__(self, db: sqlite3.Connection, tenant: str):
        self._db, self.tenant = db, tenant

    def _all(self, name: str, *args):
        return self._db.execute(SQL[name], (self.tenant, *args)).fetchall()

    def _one(self, name: str, *args):
        return self._db.execute(SQL[name], (self.tenant, *args)).fetchone()

    def assets(self):
        return self._all("assets")

    def asset(self, asset_id: str):
        return self._one("asset", asset_id)

    def children(self, asset_id: str) -> list[str]:
        return [r[0] for r in self._all("children", asset_id)]

    def path(self, asset_id: str) -> list[str]:
        out, cur = [], self.asset(asset_id)
        while cur:
            out.append(cur[0])
            cur = self.asset(cur[1]) if cur[1] else None
        return out[::-1]

    def points(self, asset_id: str):
        return self._all("points", asset_id)

    def point(self, point_id: str):
        return self._one("point", point_id)

    def series(self, point_id: str, start: int, end: int, plan: str = "auto"):
        """Raw readings for short windows, hourly rollups for long ones (continuous-aggregate pattern)."""
        use = plan if plan in ("raw", "rollup") else ("raw" if end - start <= RAW_MAX_WINDOW else "rollup")
        t = time.perf_counter()
        if use == "raw":
            rows = [{"ts": ts, "value": v} for ts, v in self._all("raw", point_id, start, end)]
        else:
            rows = [{"ts": b, "n": n, "avg": round(a, 2), "min": lo, "max": hi} for b, n, a, lo, hi in self._all("rollup", point_id, start - start % 3600, end)]
        return {"plan": use, "rows": rows, "ms": round((time.perf_counter() - t) * 1000, 2)}

    def latest(self, point_id: str):
        return self._one("latest", point_id)

    def events(self):
        return self._all("events")

    def hall_power(self, start: int, end: int):
        return self._all("hall_power", start, end)

    def point_unit(self, point_id: str) -> str | None:
        r = self._one("known_point", point_id)
        return r[0] if r else None

    def put_reading(self, point_id: str, ts: int, value: float, quality: int) -> bool:
        cur = self._db.execute(SQL["put_reading"], (self.tenant, point_id, ts, value, quality))
        return cur.rowcount == 1

    def dead_letter(self, reason: str, body: str) -> None:
        self._db.execute(SQL["put_dead"], (self.tenant, int(time.time()), reason, body[:300]))

    def dead_letters(self):
        return self._all("dead")

    def reading_count(self) -> int:
        return self._one("count_readings")[0]


def window() -> tuple[int, int]:
    return data.T0, data.T0 + data.DAYS * 86400
