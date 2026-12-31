"""Raw files to bronze, silver and gold tables in an in-memory SQLite database, then the gate."""
import csv
import datetime as dt
import io
import re
import sqlite3
import time

from . import samples, sql

MAX_CHARS = 120_000
MAX_LINES = 2000
HEADS = {"orders": samples.ORDER_HEAD, "customers": samples.CUSTOMER_HEAD,
         "products": samples.PRODUCT_HEAD, "control": samples.CONTROL_HEAD}
RULES = {
    "decimal_comma": "Read amounts written as 1.234,50",
    "latest_customer": "Keep only the latest CRM row of each customer",
    "unknown_member": "Keep orders of customers not in the CRM, as 'Unassigned'",
}


class BadFile(ValueError):
    pass


def money(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100:,}.{abs(cents) % 100:02d}"


def _plain(text):
    m = re.fullmatch(r"(-?)(\d{1,12})(?:\.(\d{1,2}))?", (text or "").strip())
    if not m:
        return None
    value = int(m[2]) * 100 + int((m[3] or "0").ljust(2, "0"))
    return -value if m[1] else value


def _comma(text):
    m = re.fullmatch(r"(-?)(\d{1,3}(?:\.\d{3})*|\d{1,12}),(\d{2})", (text or "").strip())
    if not m:
        return None
    value = int(m[2].replace(".", "")) * 100 + int(m[3])
    return -value if m[1] else value


def _date(text):
    try:
        return dt.date.fromisoformat((text or "").strip()).isoformat() if len((text or "").strip()) == 10 else None
    except ValueError:
        return None


def _int(text):
    t = (text or "").strip()
    return int(t) if re.fullmatch(r"-?\d{1,9}", t) else None


def parse(name, text):
    """Returns (rows as text with their line number, lines that do not have the right number of fields)."""
    if len(text) > MAX_CHARS or text.count("\n") > MAX_LINES:
        raise BadFile(f"{name}.csv is larger than this page takes ({MAX_LINES} lines)")
    head = HEADS[name].split(",")
    try:
        lines = list(csv.reader(io.StringIO(text), strict=True))
    except csv.Error as e:
        raise BadFile(f"{name}.csv cannot be read as CSV: {e}") from e
    if not lines or [h.strip() for h in lines[0]] != head:
        raise BadFile(f"{name}.csv must start with the line {HEADS[name]}")
    rows, broken = [], []
    for number, line in enumerate(lines[1:], start=2):
        if not line:
            continue
        if len(line) != len(head):
            broken.append((number, f"{len(line)} fields, {len(head)} expected"))
        else:
            rows.append([number, *[v.strip() for v in line]])
    return rows, broken


class Run:
    def __init__(self, files, rules):
        self.rules = {k: bool(rules.get(k)) for k in RULES}
        self.log, self.statements = [], []
        self.db = db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        comma = self.rules["decimal_comma"]

        def to_cents(t):
            value = _plain(t)
            return _comma(t) if value is None and comma else value

        def guess_cents(t):
            value = _plain(t)
            return _comma(t) if value is None else value

        db.create_function("to_cents", 1, to_cents, deterministic=True)
        db.create_function("guess_cents", 1, guess_cents, deterministic=True)
        db.create_function("to_date", 1, _date, deterministic=True)
        db.create_function("to_int", 1, _int, deterministic=True)
        db.execute("CREATE TABLE quarantine (file TEXT, line_no INTEGER, reason TEXT, cents INTEGER)")
        self.lines = {}
        for name, head in HEADS.items():
            start = time.perf_counter()
            rows, broken = parse(name, files.get(name, ""))
            cols = head.split(",")
            db.execute(f"CREATE TABLE bronze_{name} (line_no INTEGER, {', '.join(c + ' TEXT' for c in cols)})")
            db.executemany(f"INSERT INTO bronze_{name} VALUES ({', '.join('?' * (len(cols) + 1))})", rows)
            db.executemany("INSERT INTO quarantine VALUES (?, ?, ?, NULL)",
                           [(f"{name}.csv", n, reason) for n, reason in broken])
            self.lines[name] = len(rows) + len(broken)
            self._note(f"bronze_{name}", len(rows), start)
        control = db.execute("SELECT * FROM bronze_control WHERE file = 'orders.csv'").fetchone()
        self.expected = None
        if control:
            expected = (_int(control["rows"]), _int(control["orders"]), _plain(control["amount"]))
            if None not in expected:
                self.expected = dict(zip(("rows", "orders", "cents"), expected, strict=True))
        if not self.expected:
            raise BadFile("control.csv needs one line for orders.csv with rows, orders and amount")
        self._step("quarantine", sql.QUARANTINE, "quarantine")
        self._step("silver_orders", sql.SILVER_ORDERS)
        latest = self.rules["latest_customer"]
        self._step("gold_dim_customer", sql.DIM_CUSTOMER_LATEST if latest else sql.DIM_CUSTOMER_ALL)
        if self.rules["unknown_member"]:
            self._step("unknown members", sql.UNKNOWN_MEMBERS, "gold_dim_customer")
        self._step("gold_dim_product", sql.DIM_PRODUCT)
        self._step("gold_fact_sales", sql.FACT)
        self.checks = self._checks()
        self.published = all(c["ok"] for c in self.checks)

    def _note(self, step, rows, start):
        self.log.append({"step": step, "rows": rows, "ms": round((time.perf_counter() - start) * 1000, 2)})

    def _step(self, name, statement, table=None):
        start = time.perf_counter()
        self.db.execute(statement)
        self.statements.append({"step": name, "sql": statement})
        self._note(name, self.one(f"SELECT COUNT(*) FROM {table or name}"), start)

    def one(self, query, *args):
        return self.db.execute(query, args).fetchone()[0]

    def all(self, query, *args):
        return [dict(r) for r in self.db.execute(query, args)]

    def _checks(self):
        expected, out = self.expected, []

        def check(key, label, want, got, causes, as_money=False):
            show = money if as_money else str
            out.append({"key": key, "label": label, "expected": show(want), "found": show(got),
                        "ok": want == got, "causes": [] if want == got else causes})

        held = self.all("SELECT file, line_no, reason, cents FROM quarantine ORDER BY file, line_no")
        held_causes = [f"{h['file']} line {h['line_no']}: {h['reason']}" for h in held]
        lines = self.lines["orders"]
        short = expected["rows"] - lines
        check("lines", "Lines in orders.csv against the source's control file", expected["rows"], lines,
              [(f"{abs(short)} lines {'missing from' if short > 0 else 'more than announced in'} the file: "
                "ask the source for a new export; no cleaning rule can repair this")])
        check("rejected", "Lines set aside as unreadable", 0, len(held), held_causes)
        orders = self.one("SELECT COUNT(*) FROM silver_orders")
        check("orders", "Orders after cleaning against the control file", expected["orders"], orders,
              [f"{expected['orders'] - orders} orders not in the cleaned table"])
        silver = self.one("SELECT COALESCE(SUM(amount_cents), 0) FROM silver_orders")
        gap = expected["cents"] - silver
        causes = []
        read = sum(h["cents"] or 0 for h in held)
        if read:
            causes.append(f"{money(read)} sits in lines set aside above")
        if short > 0:
            causes.append(f"{short} lines never arrived")
        if not causes:
            causes.append("no line was set aside and none is missing: an amount differs from the source's books")
        elif read and gap != read and short <= 0:
            causes.append(f"{money(gap - read)} is not explained by those lines")
        check("amount", "Cleaned order amount against the control total", expected["cents"], silver, causes, True)

        doubled = self.all("SELECT customer_id, COUNT(*) AS n FROM gold_dim_customer "
                           "GROUP BY customer_id HAVING n > 1")
        doubled += self.all("SELECT product_id AS customer_id, COUNT(*) AS n FROM gold_dim_product "
                            "GROUP BY product_id HAVING n > 1")
        check("keys", "Each customer and product appears once", 0, len(doubled),
              [f"{d['customer_id']} has {d['n']} rows, so every order of it is counted {d['n']} times" for d in doubled])
        lost = self.all("""SELECT order_id, customer_id, product_id, amount_cents,
            customer_id NOT IN (SELECT customer_id FROM gold_dim_customer) AS no_customer
          FROM silver_orders WHERE customer_id NOT IN (SELECT customer_id FROM gold_dim_customer)
             OR product_id NOT IN (SELECT product_id FROM gold_dim_product)""")
        fact = self.one("SELECT COALESCE(SUM(amount_cents), 0) FROM gold_fact_sales")
        causes = [f"{r['order_id']} ({money(r['amount_cents'])}) drops out: "
                  + (f"customer {r['customer_id']} is not in the CRM" if r["no_customer"]
                     else f"product {r['product_id']} is not in the product list") for r in lost]
        if doubled:
            causes.append("repeated customer or product rows multiply orders in the join")
        check("join", "Reporting total against cleaned total (nothing lost or doubled in joins)",
              silver, fact, causes, True)
        return out

    def report(self):
        return self.all(sql.REPORT)

    def trace(self, region, month):
        rows = self.all("""SELECT f.order_id, f.line_no, f.amount_cents, b.order_date, b.customer_id, b.amount,
                b.updated_at, (SELECT COUNT(*) FROM bronze_orders x WHERE x.order_id = f.order_id) AS versions
            FROM gold_fact_sales f JOIN bronze_orders b ON b.line_no = f.line_no
            WHERE f.region = ? AND f.month = ? ORDER BY f.line_no""", region, month)
        for r in rows:
            r["counted"] = money(r.pop("amount_cents"))
        total = self.one("SELECT COALESCE(SUM(amount_cents), 0) FROM gold_fact_sales "
                         "WHERE region = ? AND month = ?", region, month)
        return {"region": region, "month": month, "total": money(total), "rows": rows}
