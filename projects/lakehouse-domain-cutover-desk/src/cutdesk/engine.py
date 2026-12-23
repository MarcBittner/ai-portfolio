"""Runs bronze -> silver -> gold, explains every gap against the legacy report, and gates promotion."""

from decimal import Decimal

import duckdb

from . import data, model


class Refused(Exception):
    pass


def connect() -> duckdb.DuckDBPyConnection:
    db = duckdb.connect(":memory:", config={"memory_limit": "128MB", "threads": 1})
    db.execute("CREATE TABLE bronze_customers(customer_id VARCHAR, full_name VARCHAR, email VARCHAR,"
               " tax_id VARCHAR, region VARCHAR, changed_on VARCHAR)")
    db.execute("CREATE TABLE bronze_orders(order_id VARCHAR, customer_id VARCHAR, order_date VARCHAR,"
               " amount VARCHAR, status VARCHAR, updated_at VARCHAR, source_file VARCHAR)")
    db.executemany("INSERT INTO bronze_customers VALUES (?,?,?,?,?,?)", data.CUSTOMERS)
    db.executemany("INSERT INTO bronze_orders VALUES (?,?,?,?,?,?,?)", data.ORDERS)
    db.execute("CREATE TABLE silver_customers AS " + model.SILVER_CUSTOMERS)
    db.execute("CREATE TABLE latest_orders AS " + model.LATEST_ORDERS)
    db.execute("CREATE TABLE silver_orders AS " + model.SILVER_ORDERS)
    db.execute("CREATE TABLE gold_daily_revenue AS " + model.GOLD)
    return db


def rows(db, sql: str, args=()) -> list[dict]:
    cur = db.execute(sql, list(args))
    names = [d[0] for d in cur.description]
    return [{n: str(v) if isinstance(v, (Decimal,)) or hasattr(v, "isoformat") else v
             for n, v in zip(names, r)} for r in cur.fetchall()]


def quarantine(db) -> list[dict]:
    out = []
    for name, cond in model.EXPECTATIONS:
        for r in rows(db, f"SELECT order_id, customer_id, amount, source_file FROM latest_orders "
                          f"WHERE NOT ({cond}) ORDER BY order_id"):
            out.append({**r, "expectation": name})
    return out


def money(value) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"))


def causes(db) -> dict[tuple[str, str], list[dict]]:
    """Each known legacy behaviour, with the money it moves in each (date, region) cell."""
    found: dict[tuple[str, str], list[dict]] = {}

    def add(day, region, code, text, amount):
        found.setdefault((day, region), []).append({"code": code, "text": text, "amount": money(amount)})

    customers: dict[str, list[tuple]] = {}
    for c in data.CUSTOMERS:
        customers.setdefault(c[0], []).append((c[5], c[4]))

    def region_on(cid, day):
        past = [r for changed, r in sorted(customers[cid]) if changed <= day]
        return past[-1] if past else min(customers[cid])[1]

    def current_region(cid):
        return max(customers[cid])[1]

    latest = {r["order_id"]: r for r in rows(db, "SELECT * FROM latest_orders")}
    seen: set[tuple] = set()
    for oid, cid, day, amount, status, updated, source in data.ORDERS:
        if cid not in customers:
            continue
        copy = (oid, updated, status) in seen
        seen.add((oid, updated, status))
        if copy:
            add(day, current_region(cid), "resent_file",
                f"Old job counted {oid} again from {source}", amount)
    for oid, r in latest.items():
        cid, day, amount = r["customer_id"], r["order_date"], money(r["amount"])
        if cid not in customers:
            continue
        then, now = region_on(cid, day), current_region(cid)
        if r["status"] == "cancelled":
            add(day, now, "cancelled_counted", f"Old job still counted cancelled order {oid}", amount)
            continue
        if amount <= 0:
            add(day, now, "bad_amount", f"Old job netted the negative amount on {oid}", amount)
            continue
        if then != now:
            add(day, now, "region_today", f"Old job booked {oid} to the customer's region today", amount)
            add(day, then, "region_today", f"{oid} belongs to the region on the order date", -amount)
    return found


def reconcile(db, accepted: set[str]) -> list[dict]:
    gold = {(r["order_date"], r["region"]): money(r["revenue"])
            for r in rows(db, "SELECT * FROM gold_daily_revenue")}
    legacy = {(d, r): money(v) for d, r, v in data.LEGACY_REPORT}
    why = causes(db)
    out = []
    for day, region in sorted(set(gold) | set(legacy)):
        old, new = legacy.get((day, region), money(0)), gold.get((day, region), money(0))
        diff = old - new
        items = why.get((day, region), [])
        explained = sum((i["amount"] for i in items), money(0))
        key = f"{day}|{region}"
        if diff == 0:
            status = "match"
        elif diff != explained:
            status = "unexplained"
        else:
            status = "accepted" if key in accepted else "needs_sign_off"
        out.append({"key": key, "order_date": day, "region": region, "legacy": str(old), "lakehouse": str(new),
                    "difference": str(diff), "status": status,
                    "causes": [{**i, "amount": str(i["amount"])} for i in items]})
    return out


def view(db, classes: dict, principal_id: str) -> dict:
    """The customer view as one principal reads it: column masks plus a row filter on region."""
    principal = model.PRINCIPALS.get(principal_id)
    if principal is None:
        raise Refused("Unknown principal")
    cols = ", ".join(model.mask_expr(c, cls, principal) for c, cls in classes.items())
    where, args = "valid_to IS NULL", []
    if principal["region"]:
        where += " AND region = ?"
        args.append(principal["region"])
    sql = f"SELECT {cols} FROM silver_customers WHERE {where} ORDER BY customer_id"
    return {"sql": sql.replace("?", f"'{principal['region']}'"), "rows": rows(db, sql, args)}


class Desk:
    def __init__(self):
        self.db = connect()
        self.reset()

    def reset(self):
        self.ran = False
        self.accepted: set[str] = set()
        self.classes = dict(model.COLUMNS)
        self.approved = False

    def run(self):
        self.ran = True

    def accept(self, key: str):
        row = next((r for r in self.reconciliation() if r["key"] == key), None)
        if row is None or row["status"] != "needs_sign_off":
            raise Refused("Only an explained difference can be signed off")
        self.accepted.add(key)

    def classify(self, column: str, cls: str):
        if column not in self.classes or cls not in model.CLASSES:
            raise Refused("Unknown column or classification")
        self.classes[column] = cls
        self.approved = False

    def reconciliation(self) -> list[dict]:
        return reconcile(self.db, self.accepted) if self.ran else []

    def blockers(self) -> list[str]:
        if not self.ran:
            return ["The pipeline has not run"]
        out = []
        recon = self.reconciliation()
        for status, label in (("unexplained", "unexplained"), ("needs_sign_off", "not signed off")):
            n = sum(r["status"] == status for r in recon)
            if n:
                out.append(f"{n} revenue difference{'s' if n > 1 else ''} {label}")
        missing = [c for c, cls in self.classes.items() if cls is None]
        if missing:
            out.append("Column not classified: " + ", ".join(missing))
        return out

    def approve(self):
        if self.blockers():
            raise Refused("Promotion is blocked: " + "; ".join(self.blockers()))
        self.approved = True

    def state(self) -> dict:
        counts = None
        if self.ran:
            n = {t: self.db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                 for t in ("bronze_orders", "latest_orders", "silver_orders", "gold_daily_revenue")}
            counts = {"bronze": n["bronze_orders"], "after_dedupe": n["latest_orders"],
                      "silver": n["silver_orders"], "gold": n["gold_daily_revenue"]}
        return {"ran": self.ran, "counts": counts, "quarantine": quarantine(self.db) if self.ran else [],
                "reconciliation": self.reconciliation(), "classes": self.classes,
                "class_options": model.CLASSES, "blockers": self.blockers(), "approved": self.approved,
                "principals": {k: v["label"] for k, v in model.PRINCIPALS.items()}}
