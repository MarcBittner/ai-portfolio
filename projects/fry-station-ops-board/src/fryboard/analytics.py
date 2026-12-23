"""SQL that turns raw station messages into what a restaurant operator reads."""
from .messages import FAULTS, LATE_AFTER, SHIFT_MINUTES, TARGET_SECONDS, clock

# A minute is "fault" between a fault and its recovery, "up" if a heartbeat arrived, otherwise "no_signal".
STATES = """
WITH faults AS (
  SELECT f.store_id, f.minute AS start, f.code,
         COALESCE((SELECT min(r.minute) FROM events r
                   WHERE r.store_id = f.store_id AND r.kind = 'recovered' AND r.minute > f.minute), %(end)s) AS stop
  FROM events f WHERE f.kind = 'fault'),
states AS (
  SELECT s.id AS store_id, m AS minute,
    CASE WHEN EXISTS (SELECT 1 FROM faults f WHERE f.store_id = s.id AND m >= f.start AND m < f.stop) THEN 'fault'
         WHEN EXISTS (SELECT 1 FROM events e WHERE e.store_id = s.id AND e.kind = 'heartbeat' AND e.minute = m)
           THEN 'up'
         ELSE 'no_signal' END AS state
  FROM stores s CROSS JOIN generate_series(0, %(end)s - 1) AS m)
"""

LATE = "cook_seconds > CASE item " + " ".join(
    f"WHEN '{item}' THEN {seconds + LATE_AFTER}" for item, seconds in TARGET_SECONDS.items()) + " END"


def fleet(c) -> list[dict]:
    rows = c.execute(
        STATES + f""",
        minutes AS (SELECT store_id, count(*) FILTER (WHERE state = 'up') AS up_minutes,
                      count(*) FILTER (WHERE state = 'fault') AS fault_minutes,
                      count(*) FILTER (WHERE state = 'no_signal') AS silent_minutes
                    FROM states GROUP BY store_id),
        baskets AS (SELECT store_id, count(*) AS baskets, count(*) FILTER (WHERE {LATE}) AS late
                    FROM events WHERE kind = 'basket' GROUP BY store_id),
        demand AS (SELECT store_id, sum(baskets) AS forecast FROM forecast GROUP BY store_id)
        SELECT s.id, s.name, m.up_minutes, m.fault_minutes, m.silent_minutes,
               COALESCE(b.baskets, 0) AS baskets, COALESCE(b.late, 0) AS late, d.forecast::int AS forecast
        FROM stores s JOIN minutes m ON m.store_id = s.id JOIN demand d ON d.store_id = s.id
        LEFT JOIN baskets b ON b.store_id = s.id""", {"end": SHIFT_MINUTES}).fetchall()
    for r in rows:
        heard = r["up_minutes"] + r["fault_minutes"]
        r["uptime"] = round(100 * r["up_minutes"] / heard, 1) if heard else None
        r["status"] = ("No signal" if r["silent_minutes"] >= 15 else
                       "Needs attention" if r["fault_minutes"] >= 30 else "Running")
    order = {"No signal": 0, "Needs attention": 1, "Running": 2}
    return sorted(rows, key=lambda r: (order[r["status"]], -r["fault_minutes"], r["name"]))


def detail(c, store_id: str) -> dict | None:
    store = next((r for r in fleet(c) if r["id"] == store_id), None)
    if not store:
        return None
    params = {"end": SHIFT_MINUTES, "store": store_id}
    segments = c.execute(
        STATES + """
        , marked AS (SELECT minute, state,
            minute - row_number() OVER (PARTITION BY state ORDER BY minute) AS run
          FROM states WHERE store_id = %(store)s)
        SELECT state, min(minute) AS start, count(*) AS minutes FROM marked GROUP BY state, run ORDER BY start""",
        params).fetchall()
    faults = c.execute(
        STATES + "SELECT start, stop, code FROM faults WHERE store_id = %(store)s ORDER BY start", params).fetchall()
    hours = c.execute(
        f"""SELECT f.hour, f.baskets AS forecast, count(e.*) AS cooked, count(e.*) FILTER (WHERE {LATE}) AS late
            FROM forecast f LEFT JOIN events e
              ON e.store_id = f.store_id AND e.kind = 'basket' AND e.minute / 60 = f.hour
            WHERE f.store_id = %(store)s GROUP BY f.hour, f.baskets ORDER BY f.hour""", params).fetchall()
    return {"store": store,
            "segments": segments,
            "hours": [{**h, "label": clock(h["hour"] * 60)} for h in hours],
            "faults": [{"from": clock(f["start"]), "to": clock(f["stop"]), "minutes": f["stop"] - f["start"],
                        "label": FAULTS[f["code"]][0], "action": FAULTS[f["code"]][1]} for f in faults],
            "gaps": [{"from": clock(s["start"]), "to": clock(s["start"] + s["minutes"]), "minutes": s["minutes"]}
                     for s in segments if s["state"] == "no_signal"]}
