"""Runs a check over the client's history in DuckDB and compares it with the errors the client already knows."""
from dataclasses import dataclass

import duckdb

from .config import Config
from .feeds import ClientHistory, InputError
from .sqlgen import build_sql

MONTH = 20  # business days
KEEP = 4  # replays held in memory, a plan can need dozens
TABLES = {
    "nav_file": "nav_date DATE, fund VARCHAR, asset_class VARCHAR, nav_per_share DOUBLE",
    "benchmark_file": "nav_date DATE, fund VARCHAR, benchmark_level DOUBLE",
    "distribution_file": "ex_date DATE, fund VARCHAR, amount_per_share DOUBLE",
    "error_log": "nav_date DATE, fund VARCHAR, corrected_nav DOUBLE, cause VARCHAR",
}


@dataclass
class Replay:
    rows: list[dict]
    counts: dict


def outcome(result: str, reason: str, known_error: bool) -> str:
    if result == "exception":
        return "caught" if known_error else "false alarm"
    if result == "not tested":
        return "error held" if known_error else "not tested"
    if known_error:
        return "missed"
    if result == "pass" and reason == "input missing":
        return "passed untested"
    return result


class History:
    def __init__(self, h: ClientHistory):
        self.files = h
        self.classes = sorted({r[2] for r in h.nav})
        self.causes = {(r[0], r[1]): r[3] for r in h.errors}
        self._done: dict[str, Replay] = {}
        self._db = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "48MB",
                                                       "enable_external_access": False})
        for (name, columns), rows in zip(TABLES.items(), (h.nav, h.benchmark, h.distributions, h.errors)):
            self._db.execute(f"CREATE TABLE {name} ({columns})")
            if rows:
                kinds = [c.split()[-1] for c in columns.split(", ")]
                self._db.execute(f"INSERT INTO {name} SELECT " + ", ".join(f"unnest(?::{k}[])" for k in kinds),
                                 [list(col) for col in zip(*rows)])

    def replay(self, c: Config) -> Replay:
        unknown = [n for n in c.tolerance_bps.by_asset_class if n not in self.classes]
        if unknown:
            raise InputError(f"tolerance_bps.by_asset_class: '{unknown[0]}' is not an asset class in the NAV file. "
                             f"The file has {', '.join(self.classes[:8])}.")
        sql = build_sql(c)
        done = self._done.pop(sql, None) or self._run(sql)
        self._done[sql] = done
        if len(self._done) > KEEP:
            del self._done[next(iter(self._done))]
        return done

    def _run(self, sql: str) -> Replay:
        cursor = self._db.execute(sql)
        names = [d[0] for d in cursor.description]
        rows = []
        for values in cursor.fetchall():
            row = dict(zip(names, values))
            key = (row["nav_date"], row["fund"])
            row["known_error"] = self.causes.get(key)
            row["outcome"] = outcome(row["result"], row["reason"], key in self.causes)
            row["nav_date"] = row["nav_date"].isoformat()
            rows.append(row)
        total = {k: sum(r["outcome"] == k for r in rows) for k in ("caught", "missed", "error held", "false alarm")}
        days = len({r["nav_date"] for r in rows if r["outcome"] != "first day"})
        counts = {
            "errors": len(self.causes), "caught": total["caught"], "missed": total["missed"],
            "held": total["error held"], "false_alarms": total["false alarm"],
            "passed_untested": sum(r["result"] == "pass" and r["reason"] == "input missing" for r in rows),
            "not_tested": sum(r["result"] == "not tested" for r in rows),
            "fund_days": sum(r["outcome"] != "first day" for r in rows), "days": days,
            "false_alarms_a_month": round(total["false alarm"] * MONTH / days, 1),
        }
        return Replay(rows, counts)

    def close(self) -> None:
        self._db.close()
