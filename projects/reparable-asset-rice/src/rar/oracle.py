import oracledb

from rar.scripts import AS_OF, statements

TABLES = ("conv_errors", "legacy_stage", "feed_log", "asset_audit", "allowed_moves", "assets", "vendors")


class OracleStore:
    engine = "Oracle Database (PL/SQL package and trigger)"

    def __init__(self, user, password, dsn):
        self.db = oracledb.connect(user=user, password=password, dsn=dsn)

    def install(self):
        with self.db.cursor() as cur:
            for table in TABLES:
                try:
                    cur.execute(f"DROP TABLE {table} CASCADE CONSTRAINTS PURGE")
                except oracledb.DatabaseError as e:
                    if e.args[0].code != 942:
                        raise
            for name in ("01_schema.sql", "02_seed.sql", "03_extension.sql", "04_package.sql"):
                for stmt in statements(name):
                    cur.execute(stmt)
                    if cur.warning:
                        cur.execute("SELECT name, line, text FROM user_errors ORDER BY name, sequence")
                        raise RuntimeError(f"{name}: {cur.fetchall()}")
        self.db.commit()

    def rows(self, sql):
        with self.db.cursor() as cur:
            cur.execute(sql)
            return _dicts(cur)

    def convert(self):
        with self.db.cursor() as cur:
            cur.callproc("rar_rice.convert_legacy")
        self.db.commit()

    def apply_feed(self, line):
        with self.db.cursor() as cur:
            result = cur.callfunc("rar_rice.apply_feed", str, [line])
        self.db.commit()
        return result

    def overdue(self, as_of=AS_OF):
        with self.db.cursor() as cur:
            ref = cur.callfunc("rar_rice.overdue", oracledb.DB_TYPE_CURSOR, [as_of])
            return _dicts(ref)

    def snapshot(self):
        return {
            "assets": self.rows(
                "SELECT serial_no, vendor_code, status, TO_CHAR(status_on, 'YYYY-MM-DD') status_on FROM assets ORDER BY serial_no"
            ),
            "rejected": self.rows("SELECT row_no, reason FROM conv_errors ORDER BY row_no"),
            "feed": self.rows("SELECT msg_id, result FROM feed_log ORDER BY log_id"),
            "audit": self.rows(
                "SELECT serial_no, from_status, to_status, TO_CHAR(event_on, 'YYYY-MM-DD') event_on FROM asset_audit ORDER BY audit_id"
            ),
            "overdue": self.overdue(),
        }


def _dicts(cur):
    names = [c[0].lower() for c in cur.description]
    return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]
