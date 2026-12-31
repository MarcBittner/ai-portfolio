"""Build bronze, silver and gold in a throwaway database, run the tests, then publish or hold."""
import sqlite3

from . import models, source


def _load(db, tables):
    for name, rows in tables.items():
        cols = list(rows[0])
        db.execute(f"CREATE TABLE bronze_{name} ({', '.join(cols)})")
        db.executemany(f"INSERT INTO bronze_{name} VALUES ({', '.join('?' * len(cols))})",
                       [[r[c] for c in cols] for r in rows])


def _rows(db, sql):
    cur = db.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def silver_sql(change=None, fixed=False):
    parts = dict(models.PLAIN, **(models.FIXES[change][0] if fixed and change else {}))
    return {"silver_loans": models.SILVER_LOANS.format(**parts),
            "silver_customers": models.SILVER_CUSTOMERS.format(**parts)}


def build(tables, sql):
    db = sqlite3.connect(":memory:")
    try:
        _load(db, tables)
        errors, gold, tests = [], {}, []
        for name, query in [*sql.items(), *models.GOLD.items()]:
            try:
                db.execute(f"CREATE TABLE {name} AS {query}")
            except sqlite3.OperationalError as e:
                errors.append({"model": name, "error": str(e)})
        if not errors:
            for label, query in models.TESTS:
                bad = _rows(db, query)
                tests.append({"test": label, "failed": len(bad), "example": bad[:3]})
            gold = {name: _rows(db, f"SELECT * FROM {name}") for name in models.GOLD}
        return {"errors": errors, "tests": tests, "gold": gold,
                "published": not errors and not any(t["failed"] for t in tests)}
    finally:
        db.close()


def run(change, fixed=False):
    spec = source.CHANGES[change]
    today = build(source.base(), silver_sql())
    tables = source.base()
    spec["apply"](tables)
    sql = silver_sql(change, fixed)
    result = build(tables, sql)
    impact = [{"column": c, "silver": models.LINEAGE[c][0], "gold": models.LINEAGE[c][1],
               "readers": models.LINEAGE[c][2]} for c in spec["columns"]]
    return {"change": change, "fixed": fixed, "impact": impact, "errors": result["errors"],
            "tests": result["tests"], "published": result["published"],
            "live": result["gold"] if result["published"] else today["gold"],
            "unchecked": result["gold"], "today": today["gold"],
            "fix": {"note": models.FIXES[change][1], "sql": sql if fixed else silver_sql(change, True)}}
