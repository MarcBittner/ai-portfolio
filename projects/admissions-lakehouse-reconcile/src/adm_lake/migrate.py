"""Compares each table in the new environment with the old one, then reloads only the parts that differ."""

TABLES = {
    "ticket": ("ticket_id", "amount"),
    "pos_sale": ("sale_id", "amount"),
}
MONTH = "STRFTIME(business_date, '%Y-%m')"


def first_copy(db):
    """The first copy from the template, with the three faults a rebuild tends to bring."""
    db.execute("CREATE TABLE oldenv.ticket AS SELECT * FROM silver.ticket")
    db.execute("CREATE TABLE oldenv.pos_sale AS SELECT * FROM silver.pos_sale")
    db.execute("CREATE TABLE newenv.ticket AS SELECT * FROM oldenv.ticket")
    db.execute("CREATE TABLE newenv.pos_sale AS SELECT * FROM oldenv.pos_sale")
    db.execute("DELETE FROM newenv.ticket WHERE site = 'Harbour' AND business_date = DATE '2026-11-30'")
    db.execute("UPDATE newenv.pos_sale SET amount = ROUND(amount, 0) WHERE category = 'food' AND business_date >= DATE '2026-11-01'")
    db.execute(
        "INSERT INTO newenv.pos_sale SELECT * FROM oldenv.pos_sale WHERE site = 'Pier' AND business_date = DATE '2026-10-17'"
    )


def profile(db, schema, table):
    key, amount = TABLES[table]
    rows = db.execute(
        f"SELECT site, {MONTH} AS month, COUNT(*), COUNT(DISTINCT {key}), SUM({amount}) "
        f"FROM {schema}.{table} GROUP BY ALL"
    ).fetchall()
    return {(r[0], r[1]): r[2:] for r in rows}


def compare(db):
    out = []
    for table in TABLES:
        old, new = profile(db, "oldenv", table), profile(db, "newenv", table)
        parts = sorted(set(old) | set(new))
        differing = []
        for part in parts:
            a, b = old.get(part, (0, 0, 0)), new.get(part, (0, 0, 0))
            if a != b:
                differing.append(
                    {"site": part[0], "month": part[1], "old_rows": a[0], "new_rows": b[0], "old_sum": float(a[2]), "new_sum": float(b[2])}
                )
        total = lambda p, i: sum(v[i] for v in p.values())
        out.append(
            {
                "table": table,
                "old_rows": total(old, 0),
                "new_rows": total(new, 0),
                "old_keys": total(old, 1),
                "new_keys": total(new, 1),
                "old_sum": float(total(old, 2)),
                "new_sum": float(total(new, 2)),
                "differing": differing,
                "matches": not differing,
            }
        )
    return out


def rows_that_differ(db, table, site, month, limit=8):
    if table not in TABLES:
        raise KeyError(table)
    key = TABLES[table][0]
    where = f"WHERE site = $site AND {MONTH} = $month"
    out = {}
    for label, a, b in (("only_in_old", "oldenv", "newenv"), ("only_in_new", "newenv", "oldenv")):
        cursor = db.execute(
            f"SELECT * EXCLUDE (row_version) FROM (SELECT * FROM {a}.{table} {where} EXCEPT ALL SELECT * FROM {b}.{table} {where}) "
            f"ORDER BY {key} LIMIT {int(limit)}",
            {"site": site, "month": month},
        )
        names = [c[0] for c in cursor.description]
        out[label] = [{n: str(v) for n, v in zip(names, row)} for row in cursor.fetchall()]
    return out


def reload_differences(db):
    for result in compare(db):
        table = result["table"]
        for part in result["differing"]:
            params = {"site": part["site"], "month": part["month"]}
            db.execute(f"DELETE FROM newenv.{table} WHERE site = $site AND {MONTH} = $month", params)
            db.execute(f"INSERT INTO newenv.{table} SELECT * FROM oldenv.{table} WHERE site = $site AND {MONTH} = $month", params)
