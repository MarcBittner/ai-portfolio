"""The figures are SQL over the events. Only events that have arrived by a day count on that day."""

import sqlite3
from dataclasses import astuple, fields

from .rules import Arm

# An app that was offline sends at most this many days late; a renewal is judged only after that.
LATE_DAYS = 2

PER_USER = """
CREATE TEMP TABLE u AS SELECT user,
  max(CASE WHEN kind='exposure' THEN version END) version,
  max(CASE WHEN kind='exposure' THEN sub END) sub,
  max(CASE WHEN kind='exposure' THEN renews_on END) renews_on,
  min(CASE WHEN kind='exposure' THEN day END) first_day,
  min(CASE WHEN kind='exposure' THEN sent END) seen,
  min(CASE WHEN kind='trial_start' THEN sent END) trial,
  min(CASE WHEN kind='payment' THEN sent END) payment,
  min(CASE WHEN kind='cancel' THEN sent END) cancel,
  min(CASE WHEN kind='renewal' THEN sent END) renewal
FROM events WHERE world = '{world}' GROUP BY user
"""

PEOPLE = """
SELECT version, count(*), total(sub=0), total(sub=0 AND trial<=:d), total(sub=0 AND payment<=:d),
  total(sub=1), total(sub=1 AND cancel<=:d),
  total(sub=1 AND renews_on>=first_day AND renews_on<=:d-:late),
  total(sub=1 AND renews_on>=first_day AND renews_on<=:d-:late AND renewal<=:d)
FROM u WHERE seen<=:d GROUP BY version
"""

STARTS = """
SELECT u.version, total(r.s), total(r.c), total(r.s*r.s), total(r.c*r.c), total(r.s*r.c)
FROM r JOIN u USING (user) WHERE u.seen<=:d GROUP BY u.version
"""


def totals(conn: sqlite3.Connection, release: str, share: int, last_day: int) -> list[tuple[Arm, Arm]]:
    """Running totals (new, old) for each day 1..last_day."""
    world = f"{release}:{int(share)}"
    if release not in ("android", "ios", "web"):
        raise ValueError(release)
    for table in ("u", "d", "r"):
        conn.execute(f"DROP TABLE IF EXISTS temp.{table}")
    conn.execute(PER_USER.format(world=world))
    conn.execute("CREATE INDEX temp.u_user ON u(user)")
    conn.execute(
        "CREATE TEMP TABLE d AS SELECT user, sent, total(kind='app_start') s, total(kind='crash') c "
        "FROM events WHERE world = ? AND kind IN ('app_start','crash') GROUP BY user, sent", (world,))
    conn.execute("CREATE INDEX temp.d_sent ON d(sent)")
    conn.execute("CREATE TEMP TABLE r (user INTEGER PRIMARY KEY, s INTEGER, c INTEGER)")
    series = []
    for d in range(1, last_day + 1):
        conn.execute("INSERT INTO r SELECT user, s, c FROM d WHERE sent = ? "
                     "ON CONFLICT(user) DO UPDATE SET s = s + excluded.s, c = c + excluded.c", (d,))
        args = {"d": d, "late": LATE_DAYS}
        people = {row[0]: row[1:] for row in conn.execute(PEOPLE, args)}
        starts = {row[0]: row[1:] for row in conn.execute(STARTS, args)}
        series.append(tuple(
            Arm(*(int(v) for v in (*people.get(arm, (0,) * 8), *starts.get(arm, (0,) * 5))))
            for arm in ("new", "old")))
    return series


def store(conn: sqlite3.Connection, world: str, series: list[tuple[Arm, Arm]]) -> None:
    names = [f.name for f in fields(Arm)]
    conn.execute(f"CREATE TABLE IF NOT EXISTS totals (world TEXT, day INTEGER, arm TEXT, {', '.join(names)}, "
                 "PRIMARY KEY (world, day, arm))")
    marks = ",".join("?" * (3 + len(names)))
    conn.executemany(f"INSERT OR REPLACE INTO totals VALUES ({marks})", [
        (world, day, arm, *astuple(value))
        for day, pair in enumerate(series, 1) for arm, value in zip(("new", "old"), pair)])


def stored(conn: sqlite3.Connection, release: str, share: int, day: int) -> list[tuple[Arm, Arm]]:
    rows = conn.execute("SELECT * FROM totals WHERE world = ? AND day <= ? ORDER BY day, arm",
                        (f"{release}:{share}", day)).fetchall()
    return [(Arm(*rows[i][3:]), Arm(*rows[i + 1][3:])) for i in range(0, len(rows), 2)]


def resends(conn: sqlite3.Connection, release: str, share: int, day: int) -> dict:
    got, again = conn.execute("SELECT total(stored), total(duplicates) FROM intake WHERE world = ? AND day <= ?",
                              (f"{release}:{share}", day)).fetchone()
    return {"stored": int(got), "duplicates": int(again)}
