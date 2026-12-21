import math
import random
import sqlite3
import threading

SCHEMA = """
CREATE TABLE fields (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, acres REAL NOT NULL, crop TEXT NOT NULL);
CREATE TABLE samples (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  field_id INTEGER NOT NULL REFERENCES fields(id),
  x REAL NOT NULL CHECK (x BETWEEN 0 AND 1),
  y REAL NOT NULL CHECK (y BETWEEN 0 AND 1),
  depth_cm INTEGER NOT NULL CHECK (depth_cm IN (15, 30, 60, 100)),
  organic_carbon_pct REAL NOT NULL CHECK (organic_carbon_pct BETWEEN 0 AND 20),
  ph REAL NOT NULL CHECK (ph BETWEEN 3 AND 11),
  bulk_density REAL NOT NULL CHECK (bulk_density BETWEEN 0.5 AND 2.2),
  source TEXT NOT NULL
);
CREATE INDEX samples_field ON samples(field_id);
"""

FIELDS = [("North 40", 40.0, "corn", 3.1), ("River Bottom", 62.5, "soybeans", 2.2), ("Ridge Pasture", 28.0, "pasture", 1.4)]


class Store:
    def __init__(self) -> None:
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.conn.executescript(SCHEMA)
        self._seed()

    def _seed(self) -> None:
        rng = random.Random(7)
        for i, (name, acres, crop, base) in enumerate(FIELDS, start=1):
            self.conn.execute("INSERT INTO fields VALUES (?, ?, ?, ?)", (i, name, acres, crop))
            for _ in range(14):
                x, y = round(rng.random(), 3), round(rng.random(), 3)
                carbon = round(max(0.3, base + 1.2 * math.sin(5 * x) * math.cos(4 * y) + rng.uniform(-0.25, 0.25)), 2)
                self.conn.execute(
                    "INSERT INTO samples (field_id, x, y, depth_cm, organic_carbon_pct, ph, bulk_density, source) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (i, x, y, 30, carbon, round(rng.uniform(5.6, 7.4), 1), round(rng.uniform(1.1, 1.6), 2), "seed"),
                )
        self.conn.commit()

    def fields(self) -> list[dict]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT f.id, f.name, f.acres, f.crop, COUNT(s.id) AS samples FROM fields f "
                "LEFT JOIN samples s ON s.field_id = f.id GROUP BY f.id ORDER BY f.id"
            ).fetchall()
        return [dict(r) for r in rows]

    def field_exists(self, field_id: int) -> bool:
        with self.lock:
            return self.conn.execute("SELECT 1 FROM fields WHERE id = ?", (field_id,)).fetchone() is not None

    def samples(self, field_id: int) -> list[dict]:
        with self.lock:
            rows = self.conn.execute("SELECT * FROM samples WHERE field_id = ? ORDER BY id", (field_id,)).fetchall()
        return [dict(r) for r in rows]

    def summary(self, field_id: int) -> dict:
        with self.lock:
            r = self.conn.execute(
                "SELECT COUNT(*) AS n, AVG(organic_carbon_pct) AS carbon, MIN(organic_carbon_pct) AS carbon_min, "
                "MAX(organic_carbon_pct) AS carbon_max, AVG(ph) AS ph, AVG(bulk_density) AS bd "
                "FROM samples WHERE field_id = ?",
                (field_id,),
            ).fetchone()
            acres = self.conn.execute("SELECT acres FROM fields WHERE id = ?", (field_id,)).fetchone()["acres"]
        n = r["n"]
        if not n:
            return {"samples": 0, "acres": acres}
        carbon = r["carbon"]
        return {
            "samples": n,
            "acres": acres,
            "carbon_mean": round(carbon, 2),
            "carbon_min": r["carbon_min"],
            "carbon_max": r["carbon_max"],
            "ph_mean": round(r["ph"], 2),
            "bulk_density_mean": round(r["bd"], 2),
            "carbon_stock_t_per_acre": round(carbon / 100 * r["bd"] * 0.3 * 4046.86, 1),
            "samples_per_100_acres": round(n / acres * 100, 1),
        }

    def add_sample(self, field_id: int, s: dict) -> dict:
        with self.lock:
            cur = self.conn.execute(
                "INSERT INTO samples (field_id, x, y, depth_cm, organic_carbon_pct, ph, bulk_density, source) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'api')",
                (field_id, s["x"], s["y"], s["depth_cm"], s["organic_carbon_pct"], s["ph"], s["bulk_density"]),
            )
            self.conn.commit()
            row = self.conn.execute("SELECT * FROM samples WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)
