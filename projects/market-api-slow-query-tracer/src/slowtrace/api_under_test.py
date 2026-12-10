"""The market data endpoint being watched, and the trace it emits.

Rows, query plans and VM step counts are real. Milliseconds are a fixed cost per unit of work, so every visitor sees the same numbers.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass

from . import db

RANGE_SQL = "SELECT ts, price, size FROM trades WHERE instrument_id = ? AND ts BETWEEN ? AND ? ORDER BY ts"
LOOKUP_SQL = "SELECT id, symbol, tick_size FROM instruments WHERE symbol = ?"
BATCH_SQL = "SELECT id, symbol, tick_size FROM instruments WHERE symbol IN ({})"

MS_PER_STEP = 0.0016
MS_ROUND_TRIP = 6.0
MS_PER_ROW_ENCODE = 0.4


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    blurb: str
    time_index: bool = True
    symbols: int = 1
    window: int = 60
    send_ms: float = 8.0
    bad_minutes: int = 60
    host_note: str = "ss -ti on api-2: retrans 0/4, rtt 1.9 ms"


SCENARIOS = {s.key: s for s in (
    Scenario("dropped_index", "A release drops an index", "A schema migration shipped an hour ago. Range requests are now slow.", time_index=False),
    Scenario("lookup_loop", "One query per symbol", "A new client asks for 80 symbols at once. Every query looks fast on its own.", symbols=80, window=4),
    Scenario("huge_response", "The query is fine, Python is not", "A customer pulls a whole session with no page limit.", window=1000),
    Scenario("bad_network", "Slow below the application", "Requests are slow on one host. The database dashboard is green.",
             send_ms=420.0, host_note="ss -ti on api-2: retrans 3/911, rto 408 ms, cwnd 2"),
    Scenario("short_blip", "A three-minute blip", "Slow for three minutes during a failover, then normal.", send_ms=420.0, bad_minutes=3,
             host_note="ss -ti on api-2: retrans 0/57, rto 404 ms (during the failover only)"),
)}


def encode(rows: list[tuple]) -> str:
    return "\n".join(json.dumps({"ts": ts, "price": price, "size": size}) for ts, price, size in rows)


def request(sc: Scenario, seed: int = 0) -> dict:
    rng = random.Random(f"{sc.key}:{seed}")
    con = db.shared(sc.time_index)
    first = rng.randrange(0, len(db.SYMBOLS) - sc.symbols + 1)
    wanted = db.SYMBOLS[first:first + sc.symbols]
    span = sc.window * db.STEP
    start = rng.randrange(0, db.PER_SYMBOL * db.STEP - span + 1, db.STEP)
    spans: list[dict] = []

    def add(name: str, kind: str, ms: float, **extra) -> None:
        spans.append({"id": f"s{len(spans) + 1}", "name": name, "kind": kind, "ms": round(ms * rng.uniform(0.95, 1.05), 2), **extra})

    add("auth + usage meter", "app", 4.0)
    rows: list[tuple] = []
    for symbol in wanted:
        found, steps = db.run(con, LOOKUP_SQL, (symbol,))
        add("db: find instrument", "db", MS_ROUND_TRIP + steps * MS_PER_STEP, sql=LOOKUP_SQL, params=[symbol], steps=steps, rows=len(found))
        params = (found[0][0], start, start + span - db.STEP)
        got, steps = db.run(con, RANGE_SQL, params)
        if sc.symbols == 1:
            add("db: read trades", "db", MS_ROUND_TRIP + steps * MS_PER_STEP, sql=RANGE_SQL, params=list(params), steps=steps, rows=len(got))
        rows += got
    if sc.symbols > 1:
        add("db: read trades (pipelined)", "db", MS_ROUND_TRIP + len(rows) * 0.01, sql=RANGE_SQL, params=[], steps=0, rows=len(rows))
    add("python: encode JSON", "encode", len(rows) * MS_PER_ROW_ENCODE + 1.0, rows=len(rows))
    add("send to client", "send", sc.send_ms)
    return {"trace_id": f"{sc.key}-{seed:02d}", "endpoint": "GET /v0/timeseries.get_range", "symbols": len(wanted), "rows": len(rows),
            "ms": round(sum(s["ms"] for s in spans), 1), "spans": spans}
