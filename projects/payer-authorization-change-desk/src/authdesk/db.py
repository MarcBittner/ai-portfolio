import os
from datetime import date, timedelta
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, create_engine, text

BACKFILL_BATCH = 15
TODAY = date(2027, 3, 1)


def engine_for(url: str | None = None):
    url = url or os.environ["DATABASE_URL"]
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix) :]
    return create_engine(url, pool_pre_ping=True)


def migrate(conn: Connection, revision: str, *, down: bool = False) -> None:
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    cfg.attributes["connection"] = conn
    (command.downgrade if down else command.upgrade)(cfg, revision)


def revision(conn: Connection) -> str | None:
    if not conn.execute(text("SELECT to_regclass('alembic_version')")).scalar():
        return None
    return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()


def reset(conn: Connection) -> None:
    if revision(conn):
        migrate(conn, "base", down=True)
    migrate(conn, "0001")
    seed(conn)


FIRST = ["Ada", "Bo", "Cyrus", "Dana", "Eli", "Farah", "Gus", "Hana", "Ivo", "Juno", "Kofi", "Lena", "Milo", "Nia", "Omar", "Pia", "Quin", "Rosa", "Sami", "Tova"]
LAST = ["Alder", "Birch", "Cedar", "Dune", "Elm", "Fern", "Grove", "Hale", "Iris", "Juniper"]
SERVICES = [("97110", "Physical therapy"), ("70553", "MRI brain"), ("90837", "Psychotherapy"), ("95810", "Sleep study")]


def seed(conn: Connection) -> None:
    for i in range(40):
        member = f"M{1000 + i}"
        cpt, service = SERVICES[i % 4]
        conn.execute(
            text("INSERT INTO members VALUES (:m, :n, :p)"),
            {"m": member, "n": f"{FIRST[i % 20]} {LAST[(i * 3) % 10]}", "p": "Senior Advantage HMO"},
        )
        visit_day = TODAY + timedelta(days=1 + i % 12)
        auth = f"AUTH-{5000 + i}"
        status, left, end = "approved", 6, TODAY + timedelta(days=60)
        kind = i % 8
        if kind == 3:
            status = "pended"
        elif kind == 4:
            left = 0
        elif kind == 5:
            end = TODAY
        elif kind == 6:
            status = "denied"
        if kind != 7:
            conn.execute(
                text(
                    "INSERT INTO authorizations (auth_number, member_id, cpt, status, units_remaining, valid_from,"
                    " valid_to) VALUES (:a, :m, :c, :s, :u, :f, :t)"
                ),
                {"a": auth, "m": member, "c": cpt, "s": status, "u": left, "f": TODAY - timedelta(days=30), "t": end},
            )
            for n in range(i % 3 + 1):
                conn.execute(
                    text("INSERT INTO visits VALUES (:id, :m, :c, :s, :d, true, :a)"),
                    {"id": 1000 + i * 10 + n, "m": member, "c": cpt, "s": service, "a": auth,
                     "d": TODAY - timedelta(days=7 * (n + 1))},
                )
        conn.execute(
            text("INSERT INTO visits VALUES (:id, :m, :c, :s, :d, false, NULL)"),
            {"id": i + 1, "m": member, "c": cpt, "s": service, "d": visit_day},
        )


def audit(conn: Connection, action: str, detail: str) -> None:
    conn.execute(
        text("INSERT INTO audit_log (id, action, detail) SELECT coalesce(max(id), 0) + 1, :a, :d FROM audit_log"),
        {"a": action, "d": detail},
    )


def remaining_sql(rev: str) -> str:
    if rev == "0001":
        return "a.units_remaining"
    if rev == "0002":
        # Rows the backfill has not reached still answer from the old column.
        return "coalesce(a.units_approved - a.units_used, a.units_remaining)"
    return "a.units_approved - a.units_used"


def backfill(conn: Connection) -> int:
    done = conn.execute(
        text(
            "UPDATE authorizations a SET units_used = v.used, units_approved = a.units_remaining + v.used FROM ("
            "  SELECT x.auth_number, count(s.id) AS used FROM authorizations x"
            "  LEFT JOIN visits s ON s.auth_number = x.auth_number AND s.completed"
            "  WHERE x.units_approved IS NULL GROUP BY x.auth_number ORDER BY x.auth_number LIMIT :n"
            ") v WHERE a.auth_number = v.auth_number"
        ),
        {"n": BACKFILL_BATCH},
    )
    return done.rowcount


def pending_backfill(conn: Connection) -> int:
    if revision(conn) != "0002":
        return 0
    return conn.execute(text("SELECT count(*) FROM authorizations WHERE units_approved IS NULL")).scalar_one()
