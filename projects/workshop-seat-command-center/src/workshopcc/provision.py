"""Plan a persona-based workshop: preflight checks, then Snowflake setup and teardown SQL."""

import re
import sqlite3
from dataclasses import dataclass
from datetime import date

from . import spend
from .store import AS_OF

# persona: (database privileges, credits per seat for one workshop day)
PERSONAS = {
    "Analyst": ("SELECT", 0.5),
    "Data engineer": ("SELECT, INSERT, UPDATE, DELETE", 1.5),
    "Admin": ("ALL PRIVILEGES", 1.0),
}
REGIONS = {"US": "US-hosted account", "EU": "EU-hosted account"}
USD_PER_CREDIT = 3.0
MAX_SEATS = 250
MAX_DAYS = 14


@dataclass(frozen=True)
class Workshop:
    code: str
    region: str
    seats: dict[str, int]
    start: date
    days: int
    eu_attendees: bool = False

    @property
    def total(self) -> int:
        return sum(self.seats.values())

    @property
    def expires_in(self) -> int:
        return (self.start - AS_OF).days + self.days + 1

    @property
    def credits(self) -> float:
        return sum(PERSONAS[p][1] * n for p, n in self.seats.items()) * self.days

    @property
    def usd(self) -> float:
        return self.credits * USD_PER_CREDIT


def preflight(db: sqlite3.Connection, ws: Workshop) -> list[tuple[bool, str]]:
    snowflake = next(r for r in spend.forecast(db) if r["platform"] == "Snowflake")
    room = snowflake["budget"] - snowflake["forecast"]
    code_ok = bool(re.fullmatch(r"[A-Z][A-Z0-9_]{2,20}", ws.code))
    exists = db.execute("SELECT 1 FROM workshops WHERE name = ?", (ws.code,)).fetchone()
    return [
        (code_ok and not exists,
         "Workshop code is new and uses only capitals, digits and underscores"),
        (0 < ws.total <= MAX_SEATS, f"{ws.total} seats (1 to {MAX_SEATS} allowed)"),
        (0 < ws.days <= MAX_DAYS and ws.start >= AS_OF,
         f"Starts {ws.start:%d %b}, runs {ws.days} day(s), seats expire on their own"),
        (ws.region == "EU" or not ws.eu_attendees,
         f"Attendee data stays in region: {REGIONS[ws.region]}"),
        (ws.usd <= room,
         f"Estimated ${ws.usd:,.0f}; " + (
             f"${room:,.0f} left in this month's Snowflake budget" if room >= 0
             else f"Snowflake is already forecast ${-room:,.0f} over budget this month")),
    ]


def seat_names(ws: Workshop) -> list[tuple[str, str]]:
    names, n = [], 0
    for persona in PERSONAS:
        for _ in range(ws.seats.get(persona, 0)):
            n += 1
            names.append((f"{ws.code}_{n:03d}", persona))
    return names


def _role(ws: Workshop, persona: str) -> str:
    return f"{ws.code}_{persona.upper().replace(' ', '_')}"


def setup_sql(ws: Workshop) -> str:
    wh, db_, rm = f"{ws.code}_WH", f"{ws.code}_DB", f"{ws.code}_RM"
    quota = max(1, round(ws.credits * 1.2))
    lines = [
        f"-- {ws.code}: {ws.total} seats, {REGIONS[ws.region]}",
        f"CREATE RESOURCE MONITOR IF NOT EXISTS {rm} WITH CREDIT_QUOTA = {quota}",
        "  TRIGGERS ON 80 PERCENT DO NOTIFY ON 100 PERCENT DO SUSPEND;",
        f"CREATE WAREHOUSE IF NOT EXISTS {wh} WAREHOUSE_SIZE = 'XSMALL'",
        f"  AUTO_SUSPEND = 60 AUTO_RESUME = TRUE RESOURCE_MONITOR = {rm};",
        f"CREATE DATABASE IF NOT EXISTS {db_};",
    ]
    for persona, count in ws.seats.items():
        if not count:
            continue
        role = _role(ws, persona)
        lines += [
            f"CREATE ROLE IF NOT EXISTS {role};",
            f"GRANT USAGE ON WAREHOUSE {wh} TO ROLE {role};",
            f"GRANT USAGE ON DATABASE {db_} TO ROLE {role};",
            f"GRANT USAGE ON ALL SCHEMAS IN DATABASE {db_} TO ROLE {role};",
            f"GRANT {PERSONAS[persona][0]} ON ALL TABLES IN SCHEMA {db_}.PUBLIC TO ROLE {role};",
        ]
    for user, persona in seat_names(ws):
        role = _role(ws, persona)
        lines += [
            f"CREATE USER IF NOT EXISTS {user} DEFAULT_ROLE = {role} DEFAULT_WAREHOUSE = {wh}",
            f"  MUST_CHANGE_PASSWORD = TRUE DAYS_TO_EXPIRY = {ws.expires_in};",
            f"GRANT ROLE {role} TO USER {user};",
        ]
    return "\n".join(lines)


def teardown_sql(ws: Workshop) -> str:
    lines = [f"DROP USER IF EXISTS {user};" for user, _ in seat_names(ws)]
    lines += [f"DROP ROLE IF EXISTS {_role(ws, p)};" for p, n in ws.seats.items() if n]
    lines += [
        f"DROP DATABASE IF EXISTS {ws.code}_DB;",
        f"DROP WAREHOUSE IF EXISTS {ws.code}_WH;",
        f"DROP RESOURCE MONITOR IF EXISTS {ws.code}_RM;",
    ]
    return "\n".join(lines)


def book(db: sqlite3.Connection, ws: Workshop) -> None:
    if not all(ok for ok, _ in preflight(db, ws)):
        raise ValueError("preflight failed")
    db.execute("INSERT INTO workshops VALUES (?,?,?,?)", (ws.code, ws.total, ws.region, ws.usd))
    db.commit()
