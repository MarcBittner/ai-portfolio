import re

import psycopg

OLDEST_DIRECT = "2.7.0"


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def _direct_views(conn: psycopg.Connection, env: str) -> list[dict]:
    """Views outside the product's schema that read a versioned score table instead of the stable view."""
    return conn.execute(
        """SELECT DISTINCT n.nspname || '.' || v.relname AS name, pg_get_viewdef(v.oid) AS body
           FROM pg_depend d
           JOIN pg_rewrite w ON w.oid = d.objid AND d.classid = 'pg_rewrite'::regclass
           JOIN pg_class v ON v.oid = w.ev_class
           JOIN pg_namespace n ON n.oid = v.relnamespace
           JOIN pg_class t ON t.oid = d.refobjid AND d.refclassid = 'pg_class'::regclass
           JOIN pg_namespace tn ON tn.oid = t.relnamespace
           WHERE tn.nspname = %(app)s AND t.relname LIKE 'patient\\_score\\_%%' AND n.nspname <> %(app)s
           ORDER BY 1""", {"app": f"{env}_app"}).fetchall()


def check(conn: psycopg.Connection, env: str) -> list[dict]:
    role, app, data = f"product_{env}", f"{env}_app", f"{env}_data"
    rights = conn.execute(
        """SELECT has_schema_privilege(%(role)s, %(app)s, 'CREATE') AS can_create,
                  has_table_privilege(%(role)s, %(patient)s, 'SELECT')
                    AND has_table_privilege(%(role)s, %(record)s, 'SELECT') AS can_read""",
        {"role": role, "app": app, "patient": f"{data}.patient", "record": f"{data}.record"}).fetchone()
    installed = conn.execute(f"SELECT release FROM {app}.install").fetchone()["release"]
    views = _direct_views(conn, env)
    names = ", ".join(v["name"] for v in views)
    fix_views = "\n".join(
        f"CREATE OR REPLACE VIEW {v['name']} AS\n" + re.sub(r"\bpatient_score_2_\d+\b", "patient_score", v["body"])
        for v in views)
    direct = _version(installed) >= _version(OLDEST_DIRECT)
    return [
        {"id": "path", "title": "The installed release can go straight to this one", "ok": direct, "fix": None,
         "detail": f"{installed} is installed. {OLDEST_DIRECT} or later upgrades directly."},
        {"id": "read", "title": "The product can read the records", "ok": rights["can_read"],
         "detail": f"{role} {'may read' if rights['can_read'] else 'needs SELECT on'} {data}.patient and {data}.record.",
         "fix": f"GRANT SELECT ON {data}.patient, {data}.record TO {role};"},
        {"id": "create", "title": "The product can create its new table", "ok": rights["can_create"],
         "detail": f"{role} may create in {app}." if rights["can_create"]
         else f"{role} lost CREATE on {app}. The upgrade would fail on its first statement.",
         "fix": f"GRANT CREATE ON SCHEMA {app} TO {role};"},
        {"id": "views", "title": "No customer view reads an old score table directly", "ok": not views,
         "detail": f"{names} reads the 2.7.4 table by name. After the cut-over it would go on showing old scores."
         if views else "Customer reports read the view that the cut-over switches.",
         "fix": fix_views or None},
    ]


def apply_fix(conn: psycopg.Connection, env: str, check_id: str) -> bool:
    """Runs the statement of a failed check as the customer. False when there is nothing to fix."""
    found = {c["id"]: c for c in check(conn, env)}[check_id]
    if found["ok"] or not found["fix"]:
        return False
    conn.execute(found["fix"])
    conn.execute(f"INSERT INTO {env}_app.upgrade_log (who, what) VALUES ('customer', %s)",
                 (f"Administrator fixed: {found['title'].lower()}.",))
    conn.commit()
    return True
