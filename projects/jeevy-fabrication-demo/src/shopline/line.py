from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime

from shopline import config, db, registry, sim
from shopline.seed import STATIONS

RECENT_N = 30


def new_session() -> str:
    sid = uuid.uuid4().hex
    db.q("INSERT INTO sessions (sid, sim_now) VALUES (%s, %s)", (sid, datetime.now(UTC).replace(microsecond=0)))
    return sid


def touch(sid: str) -> dict | None:
    rows = db.q("UPDATE sessions SET last_seen=now() WHERE sid=%s RETURNING *", (sid,))
    return rows[0] if rows else None


def reap() -> int:
    rows = db.q("DELETE FROM sessions WHERE last_seen < now() - make_interval(mins => %s) RETURNING sid",
                (config.SESSION_TTL_MIN,))
    for r in rows:
        sim.forget(r["sid"])
    return len(rows)


def reset(sid: str) -> None:
    with db.conn() as c:
        for t in ("live_samples", "device_counters", "dead_letter", "datasets", "audit"):
            c.execute(f"DELETE FROM {t} WHERE sid=%s", (sid,))
        c.execute("UPDATE sessions SET faults='{}', adapters='[]', sim_now=%s, sim_running=false, run_no=0 WHERE sid=%s",
                  (datetime.now(UTC).replace(microsecond=0), sid))
    sim.forget(sid)


def devices(sid: str, sess: dict) -> list[dict]:
    rows = {r["device_id"]: r for r in db.q(
        """SELECT s.device_id, count(*) AS n, min(seq) AS lo, max(seq) AS hi, max(ts) AS last_ts,
                  avg(gas_lpm) AS gas FROM live_samples s WHERE sid=%s GROUP BY 1""", (sid,))}
    counters = {r["device_id"]: r for r in db.q("SELECT * FROM device_counters WHERE sid=%s", (sid,))}
    dead = {r["device_id"]: r["n"] for r in db.q(
        "SELECT device_id, count(*) AS n FROM dead_letter WHERE sid=%s AND status='open' GROUP BY 1", (sid,))}
    schema_dead = {r["device_id"] for r in db.q(
        "SELECT DISTINCT device_id FROM dead_letter WHERE sid=%s AND status='open' AND code='schema_unregistered'",
        (sid,))}
    base = registry.station_baseline()
    recent = {r["device_id"]: float(r["g"]) for r in db.q(
        """SELECT device_id, avg(gas_lpm) AS g, count(*) AS n FROM (
             SELECT device_id, gas_lpm, row_number() OVER (PARTITION BY device_id ORDER BY ts DESC) AS rn
             FROM live_samples WHERE sid=%s) t WHERE rn <= %s GROUP BY 1 HAVING count(*) >= %s""",
        (sid, RECENT_N, RECENT_N))}
    out = []
    for dev, proc, bay, _ in STATIONS:
        r, cn = rows.get(dev), counters.get(dev, {})
        item = {"device": dev, "process": proc, "bay": bay, "received": cn.get("received", 0),
                "duplicates": cn.get("duplicates", 0), "late": cn.get("late", 0),
                "quarantined": dead.get(dev, 0), "missing": 0, "lag_s": None, "gas_z": None}
        status, note = "idle", "no data yet"
        if r:
            item["missing"] = max(0, r["hi"] - r["lo"] + 1 - r["n"] - dead.get(dev, 0))
            item["lag_s"] = max(0, int((sess["sim_now"] - r["last_ts"]).total_seconds()))
            status, note = "ok", "healthy"
            b = base[dev]
            if dev in recent:
                item["gas_z"] = round((recent[dev] - b["mu"]) / (b["sd"] / math.sqrt(RECENT_N)), 1)
            if item["gas_z"] is not None and abs(item["gas_z"]) >= 6:
                status, note = "drift", f"gas flow reads {item['gas_z']:+.0f} standard errors from this station's history (last {RECENT_N} samples)"
            if item["missing"] > 0:
                status, note = "gap", f"{item['missing']} samples missing from the sequence"
            if item["lag_s"] is not None and item["lag_s"] > 12 and item["missing"] == 0 and sess["sim_running"]:
                status, note = "stalled", f"nothing for {item['lag_s']} line-seconds"
        if dev in schema_dead:
            status, note = "schema", "batches rejected: schema version not registered"
        elif item["quarantined"] and status in ("ok", "idle"):
            status, note = "quarantine", f"{item['quarantined']} samples in the dead-letter queue"
        item["status"], item["note"] = status, note
        out.append(item)
    return out
