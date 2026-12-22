import json
import os
import shutil
import tempfile
import threading
from datetime import datetime, timedelta
from pathlib import Path

import duckdb
from dbt.cli.main import dbtRunner

from . import feeds

DBT_DIR = Path(__file__).parent / "dbt"
SLA_MINUTES = 30
ROLES = {"Operations analyst": False, "Utility supervisor": True}

BRONZE = {
    "pressure_readings": "sensor_id varchar, zone varchar, reading_at timestamp, pressure_psi double",
    "service_requests": "ticket_id varchar, zone varchar, category varchar, opened_at timestamp, "
                        "caller_name varchar, caller_phone varchar",
    "work_orders": "order_id varchar, zone varchar, order_status varchar, opened_on varchar",
}
TABLE_FOR = {"pressure": "pressure_readings", "service_requests": "service_requests", "work_orders": "work_orders"}


class Platform:
    def __init__(self, workdir: str | None = None):
        self.dir = Path(workdir or tempfile.mkdtemp(prefix="cityfeeds-"))
        self.db = str(self.dir / "city.duckdb")
        self.lock = threading.RLock()
        self._dbt = dbtRunner()
        self.reset()

    def _sql(self, sql: str, params: list | None = None) -> list[dict]:
        con = duckdb.connect(self.db)
        try:
            cur = con.execute(sql, params or [])
            names = [d[0] for d in cur.description or []]
            return [dict(zip(names, row)) for row in cur.fetchall()]
        finally:
            con.close()

    def reset(self) -> None:
        with self.lock:
            # dbt keeps the database open in this process, so the file is reused, not deleted
            self._sql("drop schema if exists bronze cascade")
            self._sql("create schema bronze")
            self._sql("create table bronze.zones (zone varchar, households integer)")
            for z in feeds.ZONES:
                self._sql("insert into bronze.zones values (?, ?)", list(z))
            for table, cols in BRONZE.items():
                self._sql(f"create table bronze.{table} ({cols}, loaded_at timestamp)")
            self.hour = feeds.HOURS[0]
            self.feed = {f: {"accepted_hour": None, "held": None, "mapping": {}, "received": 0} for f in feeds.CONTRACTS}
            self.published: list[dict] = []
            self.published_at = None
            self.audit: list[dict] = []
            self.run: dict = {}
            for f in feeds.CONTRACTS:
                self._load(f, self.hour)
            if not self.build():
                raise RuntimeError(f"first build failed: {self.run['failed']}")

    def _load(self, feed: str, hour: str) -> None:
        """Contract check, then append to bronze. A batch with unexpected columns is held whole."""
        state = self.feed[feed]
        rows = feeds.batch(feed, hour)
        for old, rule in state["mapping"].items():
            for r in rows:
                if old in r:
                    r[rule["to"]] = round(r.pop(old) * rule["factor"], 1)
        expected = feeds.CONTRACTS[feed][2]
        got = set(rows[0])
        if got != set(expected):
            state["held"] = {"hour": hour, "missing": sorted(set(expected) - got), "new": sorted(got - set(expected)),
                             "rows": len(rows)}
            return
        cols = BRONZE[TABLE_FOR[feed]]
        names = [c.split()[0] for c in cols.split(", ")]
        loaded = f"2026-12-21 {hour}"
        con = duckdb.connect(self.db)
        try:
            con.executemany(
                f"insert into bronze.{TABLE_FOR[feed]} values ({', '.join('?' * (len(names) + 1))})",
                [[r["psi" if n == "pressure_psi" else n] for n in names] + [loaded] for r in rows],
            )
        finally:
            con.close()
        state.update(accepted_hour=hour, held=None)
        state["received"] += len(rows)

    def next_hour(self) -> None:
        with self.lock:
            i = feeds.HOURS.index(self.hour)
            if i + 1 >= len(feeds.HOURS):
                raise ValueError("No more deliveries today. Reset the data to start again.")
            self.hour = feeds.HOURS[i + 1]
            for f in feeds.CONTRACTS:
                self._load(f, self.hour)
            self.build()

    def approve_mapping(self) -> None:
        with self.lock:
            held = self.feed["pressure"]["held"]
            if not held or held["new"] != ["pressure_kpa"]:
                raise ValueError("No column change is waiting for approval.")
            self.feed["pressure"]["mapping"] = {"pressure_kpa": {"to": "psi", "factor": 1 / feeds.PSI_TO_KPA}}
            # hours held while nobody approved are replayed in order
            first = feeds.HOURS.index(feeds.RENAMED_AT)
            for hour in feeds.HOURS[first: feeds.HOURS.index(self.hour) + 1]:
                self._load("pressure", hour)
            self.build()

    def build(self) -> bool:
        """dbt builds and tests; the public table only changes when every test passes."""
        os.environ["CITY_DB"] = self.db
        result = self._dbt.invoke([
            "build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR), "--quiet",
            "--target-path", str(self.dir / "target"), "--log-path", str(self.dir / "logs"),
        ])
        nodes = list(result.result.results) if result.result is not None else []
        tests = [n for n in nodes if n.node.resource_type == "test"]
        failed = [n.node.name for n in nodes if str(n.status) in ("error", "fail")]
        ok = result.success
        self.run = {
            "ok": ok,
            "hour": self.hour,
            "models": sum(1 for n in nodes if n.node.resource_type == "model" and str(n.status) == "success"),
            "tests_passed": sum(1 for n in tests if str(n.status) == "pass"),
            "tests_total": len(tests),
            "failed": failed or ([] if ok else [str(result.exception)]),
        }
        if ok:
            self.published = self._sql(
                "select s.*, z.households from main.zone_status s join bronze.zones z using (zone) "
                "order by case action when 'Send a crew' then 0 when 'Watch' then 1 when 'Crew assigned' then 2 "
                "else 3 end, zone")
            self.published_at = self.hour
        return ok

    def state(self) -> dict:
        with self.lock:
            now = datetime.strptime(self.hour, "%H:%M")
            out = []
            for key, (agency, kind, columns) in feeds.CONTRACTS.items():
                s = self.feed[key]
                age = int((now - datetime.strptime(s["accepted_hour"], "%H:%M")) / timedelta(minutes=1))
                rejected = self._sql("select count(*) as n from main.quarantine where feed = ?", [key])[0]["n"]
                out.append({
                    "key": key, "agency": agency, "kind": kind, "columns": columns, "last_accepted": s["accepted_hour"],
                    "age_minutes": age, "sla_met": age <= SLA_MINUTES, "received": s["received"],
                    "quarantined": rejected, "held": s["held"], "mapped": bool(s["mapping"]),
                })
            zones = [dict(z, pressure_as_of=z["pressure_as_of"].strftime("%H:%M"),
                          stale=z["pressure_as_of"].strftime("%H:%M") != self.hour) for z in self.published]
            return {
                "clock": self.hour, "published_at": self.published_at, "sla_minutes": SLA_MINUTES,
                "more": self.hour != feeds.HOURS[-1], "feeds": out, "zones": zones, "run": self.run,
                "quarantine": self._sql("select feed, record_id, zone, reject_reason, "
                                        "strftime(loaded_at, '%H:%M') as hour from main.quarantine "
                                        "order by loaded_at desc, feed, record_id"),
            }

    def lineage(self) -> list[dict]:
        """Read from the manifest dbt wrote on the last build, so it cannot drift from the SQL."""
        with self.lock:
            manifest = json.loads((self.dir / "target" / "manifest.json").read_text())
        parents = manifest["parent_map"]

        def name(uid: str) -> str:
            kind, _, rest = uid.partition(".")
            return ("bronze." if kind == "source" else "") + rest.split(".")[-1]

        def walk(uid: str) -> dict:
            node = manifest["nodes"].get(uid)
            return {"name": name(uid), "sql": node["raw_code"] if node else None,
                    "from": [walk(p) for p in sorted(parents.get(uid, []))]}

        return [walk(f"model.city.{m}") for m in ("zone_status", "quarantine")]

    def calls(self, zone: str, role: str) -> list[dict]:
        if role not in ROLES:
            raise ValueError("Unknown role")
        with self.lock:
            rows = self._sql("select ticket_id, category, strftime(opened_at, '%H:%M') as opened, caller_name, "
                             "caller_phone from main.stg_service_requests where zone = ? order by ticket_id", [zone])
            if not ROLES[role]:
                for r in rows:
                    r["caller_name"] = " ".join(w[0] + "." for w in r["caller_name"].split())
                    r["caller_phone"] = "***-**" + r["caller_phone"][-2:]
            self.audit.insert(0, {"clock": self.hour, "role": role, "zone": zone, "records": len(rows),
                                  "identities": "shown" if ROLES[role] else "masked"})
            del self.audit[50:]
            return rows

    def close(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)
