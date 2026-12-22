"""Month-to-date spend, month-end forecast and the cost investigation, all in SQL."""

import sqlite3

from .store import AS_OF, BUDGETS, MONTH_END, MONTH_START, SPIKE_FROM, SPIKE_RESOURCE

# Forecast = spent so far + last 7 days' daily average for each remaining day.
FORECAST_SQL = """
SELECT platform,
       SUM(usd) AS spent,
       SUM(CASE WHEN day > date(:as_of, '-7 days') THEN usd ELSE 0 END) / 7.0 AS run_rate
FROM spend WHERE day BETWEEN :start AND :as_of
GROUP BY platform
"""

FORENSICS_SQL = """
SELECT platform, resource, purpose,
       ROUND(AVG(CASE WHEN day >= :since THEN usd END), 0) AS per_day_now,
       ROUND(AVG(CASE WHEN day <  :since THEN usd END), 0) AS per_day_before
FROM spend
GROUP BY platform, resource, purpose
ORDER BY per_day_now - per_day_before DESC
"""

FIX_SQL = (
    f"ALTER WAREHOUSE {SPIKE_RESOURCE} SET WAREHOUSE_SIZE = 'XSMALL', AUTO_SUSPEND = 60;\n"
    f"ALTER WAREHOUSE {SPIKE_RESOURCE} SET RESOURCE_MONITOR = RM_FE_REHEARSAL;"
)
FIXED_DAILY = 40.0


def forecast(db: sqlite3.Connection) -> list[dict]:
    args = {"as_of": AS_OF.isoformat(), "start": MONTH_START.isoformat()}
    days_left = (MONTH_END - AS_OF).days
    fixed = is_fixed(db)
    planned = dict.fromkeys(BUDGETS, 0.0)
    planned["Snowflake"] = db.execute("SELECT COALESCE(SUM(usd), 0) FROM workshops").fetchone()[0]
    rows = []
    for platform, spent, run_rate in db.execute(FORECAST_SQL, args):
        if fixed and platform == "Snowflake":
            run_rate -= _spike_run_rate(db) - FIXED_DAILY
        month_end = spent + run_rate * days_left + planned[platform]
        rows.append(
            {
                "platform": platform,
                "spent": round(spent),
                "forecast": round(month_end),
                "budget": BUDGETS[platform],
                "over_by": max(0, round(month_end - BUDGETS[platform])),
            }
        )
    return sorted(rows, key=lambda r: (-r["over_by"], -r["forecast"]))


def _spike_run_rate(db: sqlite3.Connection) -> float:
    return db.execute(
        "SELECT SUM(usd) / 7.0 FROM spend WHERE resource = ? AND day > date(?, '-7 days')",
        (SPIKE_RESOURCE, AS_OF.isoformat()),
    ).fetchone()[0]


def forensics(db: sqlite3.Connection) -> list[dict]:
    cur = db.execute(FORENSICS_SQL, {"since": SPIKE_FROM.isoformat()})
    names = [c[0] for c in cur.description]
    return [dict(zip(names, row, strict=True)) for row in cur]


def is_fixed(db: sqlite3.Connection) -> bool:
    return db.execute("SELECT 1 FROM changes WHERE resource = ?", (SPIKE_RESOURCE,)).fetchone() is not None


def apply_fix(db: sqlite3.Connection) -> None:
    db.execute("INSERT OR IGNORE INTO changes VALUES (?)", (SPIKE_RESOURCE,))
    db.commit()


def root_cause(db: sqlite3.Connection) -> str:
    top = forensics(db)[0]
    extra = db.execute(
        "SELECT SUM(usd) - COUNT(*) * ? FROM spend WHERE resource = ? AND day >= ?",
        (top["per_day_before"], top["resource"], SPIKE_FROM.isoformat()),
    ).fetchone()[0]
    days = (AS_OF - SPIKE_FROM).days + 1
    status = "Fix applied." if is_fixed(db) else "Fix not yet applied."
    return (
        f"**What happened.** `{top['resource']}` ({top['purpose']}) went from about "
        f"${top['per_day_before']:,.0f} to ${top['per_day_now']:,.0f} a day on "
        f"{SPIKE_FROM:%d %b}, ${extra:,.0f} extra over {days} days.\n\n"
        "**Cause.** The warehouse was resized for a rehearsal and auto-suspend was turned off, "
        "so it billed around the clock, including weekends.\n\n"
        "**Fix.** Return it to XSMALL with a 60 second auto-suspend and attach a resource "
        f"monitor. {status}\n\n"
        "**Prevention.** Every workshop script sets auto-suspend and a credit quota when it "
        "creates a warehouse."
    )
