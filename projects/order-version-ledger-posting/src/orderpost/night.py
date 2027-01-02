"""The twelve messages of one night, run in a fresh database, as the page shows them."""

import csv
import json

from . import db, engine

APPROVED_AT = "2027-01-04T08:00:00Z"
PROPOSER, APPROVER = "integration developer", "finance controller"


def deliveries():
    out = json.loads((db.DATA / "inbox.json").read_text())
    for d in out:
        d["body"] = (db.DATA / "messages" / d.pop("file")).read_bytes()
    return out


def load_other_side(conn):
    with open(db.DATA / "sales_report.csv") as f:
        for r in csv.DictReader(f):
            whole, cents = r["billed"].split(".")
            conn.execute("INSERT INTO sales_report VALUES (?, ?, ?)",
                         (r["order_id"], r["site"], int(whole) * 100 + int(cents)))
    with open(db.DATA / "warehouse_count.csv") as f:
        for r in csv.DictReader(f):
            conn.execute("INSERT INTO warehouse_count VALUES (?, ?, ?, ?)",
                         (r["order_id"], r["site"], r["item_id"], int(r["units_shipped"])))


def post_night(factor=None):
    """All twelve without a rule; then, if one was chosen, approve it and send the waiting ones in again."""
    conn = db.connect()
    load_other_side(conn)
    for d in deliveries():
        engine.deliver(conn, d)
    if factor:
        engine.approve_rule(conn, factor, PROPOSER, APPROVER, APPROVED_AT)
    return conn


def money(cents):
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100:,}.{abs(cents) % 100:02d}"


def _list(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def _counted(n, one, many):
    return f"{n} {one if n == 1 else many}"


def journal_of(conn, location, order_id):
    rows = conn.execute(
        "SELECT e.id AS entry, e.inbox_id, e.variation_id, l.account, l.debit_cents, l.credit_cents, l.item_id,"
        " l.units, l.rule_version FROM journal_entry e JOIN journal_line l ON l.entry_id = e.id"
        " WHERE e.location = ? AND e.order_id = ? ORDER BY e.id, l.id", (location, order_id))
    return [{**dict(r), "account_name": engine.ACCOUNTS[r["account"]]} for r in rows]


def _verdict(conn, row, items):
    state, detail = row["state"], row["detail"]
    if state == "posted":
        lines = [x for x in journal_of(conn, row["location"], row["document_id"]) if x["inbox_id"] == row["id"]]
        billed = sum(x["debit_cents"] for x in lines if x["account"] == "1100")
        left = [f"{x['units']} {items[x['item_id']]['unit_word']}" for x in lines if x["units"]]
        first = conn.execute("SELECT min(inbox_id) FROM journal_entry WHERE location = ? AND order_id = ?",
                             (row["location"], row["document_id"])).fetchone()[0]
        start = "Posted" if first == row["id"] else "Posted only what is new"
        if row["sent_again"]:
            start += " after the rule was approved"
        return f"{start}: {money(billed)} billed, {_list(left)} left stock."
    if state == "entered":
        return "Entered, nothing shipped yet: nothing to post."
    if state == "unchanged":
        return "Nothing new to post."
    if state == "repeat":
        new_id = not conn.execute("SELECT 1 FROM inbox WHERE message_id = ? AND id < ?",
                                  (row["message_id"], row["id"])).fetchone()
        return "Repeat of a message already taken" + (", under a new message number" if new_id else "") + ": ignored."
    if state == "older":
        return (f"Older version ({detail['version']}) than the one already in the ledger ({detail['taken']}):"
                " ignored.")
    if row["reason"] == "missing_rule":
        return "Waits: no rule for how many bottles are in a case."
    return "Waits: " + detail["text"]


def _summary(rows):
    n = {}
    for r in rows:
        key = r["state"] if r["state"] != "waiting" else ("rule" if r["waits_for"] == "rule" else "other")
        n[key] = n.get(key, 0) + 1
    words = [
        ("posted", "posted", "posted"),
        ("entered", "entered but not shipped yet", "entered but not shipped yet"),
        ("unchanged", "with nothing new", "with nothing new"),
        ("repeat", "repeat ignored", "repeats ignored"),
        ("older", "older version ignored", "older versions ignored"),
        ("rule", "waits for a rule", "wait for a rule"),
        ("other", "waits", "wait"),
    ]
    return n, ", ".join(_counted(n[k], one, many) for k, one, many in words if n.get(k)) + "."


def _tie(conn, items):
    sql = (db.HERE / "sql" / "tieout.sql").read_text()
    labels = {"amount": "Amount billed", "units": "Units shipped", "orders": "Orders"}
    rows = []
    for r in conn.execute(sql).fetchall():
        show = money if r["part"] == "amount" else str
        rows.append({"part": r["part"], "label": labels[r["part"]], "sales": show(r["sales"]),
                     "ledger": show(r["ledger"]), "gap": r["ledger"] - r["sales"], "ok": r["ledger"] == r["sales"]})
    off = conn.execute(
        "SELECT c.item_id, coalesce(l.units, 0) - c.units AS gap FROM"
        " (SELECT item_id, sum(units_shipped) AS units FROM warehouse_count GROUP BY item_id) c LEFT JOIN"
        " (SELECT item_id, sum(units) AS units FROM journal_line WHERE account = '1300' GROUP BY item_id) l"
        " USING (item_id) WHERE gap <> 0").fetchall()
    stock = _list([f"{abs(o['gap'])} {items[o['item_id']]['unit_word']} too {'many' if o['gap'] > 0 else 'few'}"
                   for o in off]) if off else ""
    amount, units, orders = rows
    if all(r["ok"] for r in rows):
        return rows, "All three rows add up."
    if amount["ok"] and not units["ok"]:
        return rows, f"The money adds up, the stock does not: {stock}. Check the rule."
    parts = []
    if not amount["ok"]:
        parts.append(f"{money(abs(amount['gap']))} in money")
    if stock:
        parts.append(stock.replace(" too few", "").replace(" too many", " too many"))
    if not orders["ok"]:
        parts.append(_counted(abs(orders["gap"]), "order", "orders"))
    return rows, f"The ledger does not add up yet. It differs by {_list(parts)}."


def result(factor=None):
    conn = post_night(factor)
    items = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM item")}
    customers = {r["id"]: r["name"] for r in conn.execute("SELECT * FROM customer")}
    rows = []
    for row in engine.inbox_rows(conn):
        text = bytes(row["body"]).decode()
        confirm = conn.execute("SELECT body FROM outbox WHERE inbox_id = ?", (row["id"],)).fetchone()
        customer = text.split("<PartyIDs><ID>")[1].split("<")[0]
        rows.append({
            "number": row["id"], "received": row["received_at"], "message_id": row["message_id"],
            "order": row["document_id"], "site": row["location"], "version": int(row["variation_id"]),
            "customer": customers.get(customer, customer), "state": row["state"], "waits_for": row["waits_for"],
            "verdict": _verdict(conn, row, items), "reason": row["detail"] if row["state"] == "waiting" else None,
            "confirm_bod": confirm["body"] if confirm and row["state"] == "waiting" else None,
            "journal": journal_of(conn, row["location"], row["document_id"]), "xml": text,
        })
    counts, sentence = _summary(rows)
    ties, tie_sentence = _tie(conn, items)
    rule = conn.execute("SELECT * FROM unit_rule").fetchone()
    rows.sort(key=lambda r: (r["state"] != "waiting", r["number"]))
    return {"counts": counts, "sentence": sentence, "tie": ties, "tie_sentence": tie_sentence, "rows": rows,
            "rule": dict(rule) if rule else None}
