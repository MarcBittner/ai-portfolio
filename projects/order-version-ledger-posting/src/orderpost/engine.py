"""Which version counts, what the ledger moves by, and what waits."""

import json
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

from . import xmlmsg

TRIES_AFTER_MINUTES = (5, 15, 60)
RULE_ITEM, RULE_UNIT = "HS-500", "CS"
HEADERS = ("message_id", "tenant", "accounting_entity", "location", "document_type", "document_id", "variation_id",
           "received_at", "body")
ACCOUNTS = {
    "1100": "Money owed by customers",
    "1300": "Stock",
    "2200": "Sales tax to pay",
    "4000": "Sales",
    "5000": "Cost of goods sold",
}


class Refused(Exception):
    pass


class Wait(Exception):
    def __init__(self, reason, field, value, text, waits_for):
        super().__init__(text)
        self.reason, self.field, self.value, self.text, self.waits_for = reason, field, value, text, waits_for


def later(at, minutes):
    return (datetime.fromisoformat(at) + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def receive(conn, delivery):
    marks = ", ".join("?" * len(HEADERS))
    sql = f"INSERT INTO inbox ({', '.join(HEADERS)}) VALUES ({marks})"
    return conn.execute(sql, [delivery[h] for h in HEADERS]).lastrowid


def inbox_row(conn, inbox_id):
    row = dict(conn.execute("SELECT * FROM inbox WHERE id = ?", (inbox_id,)).fetchone())
    row["detail"] = json.loads(row["detail"]) if row["detail"] else None
    return row


def inbox_rows(conn):
    return [inbox_row(conn, r["id"]) for r in conn.execute("SELECT id FROM inbox ORDER BY id").fetchall()]


def deliver(conn, delivery):
    retry_due(conn, delivery["received_at"])
    inbox_id = receive(conn, delivery)
    process(conn, inbox_id, delivery["received_at"])
    return inbox_row(conn, inbox_id)


def process(conn, inbox_id, now=None, retry=False, again=False):
    """Inbox state, version taken and journal lines are written in one transaction, or not at all."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = conn.execute("SELECT * FROM inbox WHERE id = ?", (inbox_id,)).fetchone()
        now = now or row["received_at"]
        tries = row["tries"] + 1 if retry else row["tries"]
        conn.execute("SAVEPOINT application")
        try:
            state, detail = _apply(conn, row, now)
            wait = None
        except (Wait, xmlmsg.Broken) as problem:
            conn.execute("ROLLBACK TO application")
            if isinstance(problem, xmlmsg.Broken):
                problem = Wait("broken", problem.field, problem.value, problem.text, "person")
            wait, state = problem, "waiting"
            detail = {"field": wait.field, "value": wait.value, "text": wait.text}
        conn.execute("RELEASE application")
        waits_for, next_try = None, None
        if wait:
            waits_for = wait.waits_for
            if waits_for == "retry":
                if tries < len(TRIES_AFTER_MINUTES):
                    next_try = later(now, TRIES_AFTER_MINUTES[tries])
                else:
                    waits_for = "person"
            if row["reason"] != wait.reason:
                conn.write("INSERT INTO outbox (inbox_id, body) VALUES (?, ?)", (inbox_id, confirm_bod(row, wait, now)))
        conn.write(
            "UPDATE inbox SET processed = ?, state = ?, reason = ?, detail = ?, waits_for = ?, tries = ?,"
            " next_try_at = ?, sent_again = max(sent_again, ?) WHERE id = ?",
            (0 if wait else 1, state, wait.reason if wait else None, json.dumps(detail) if detail else None,
             waits_for, tries, next_try, int(again), inbox_id),
        )
        conn.stop_point()
        conn.execute("COMMIT")
    except BaseException as error:
        # A stop leaves the transaction open, as a dead process would.
        if type(error).__name__ != "Stop" and conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _apply(conn, row, now):
    order = xmlmsg.parse(bytes(row["body"]))
    content_says = {
        "tenant": order.tenant or row["tenant"], "accounting_entity": order.accounting_entity,
        "location": order.location, "document_type": "SalesOrder", "document_id": order.document_id,
        "variation_id": str(order.variation),
    }
    for header, value in content_says.items():
        if row[header] != value:
            raise Wait("header_mismatch", header, value,
                       f"The header {header} says {row[header][:60]}, the message says {value[:60]}.", "person")
    if conn.execute("SELECT 1 FROM inbox WHERE message_id = ? AND id < ? AND body = ?",
                    (row["message_id"], row["id"], row["body"])).fetchone():
        return "repeat", {"by": "message id"}

    key = (row["tenant"], order.accounting_entity, order.location, "SalesOrder", order.document_id, order.revision)
    state = conn.execute(
        "SELECT * FROM order_state WHERE tenant = ? AND accounting_entity = ? AND location = ?"
        " AND document_type = ? AND document_id = ? AND revision = ?", key).fetchone()
    if state and order.variation < state["variation_id"]:
        return "older", {"version": order.variation, "taken": state["variation_id"]}
    if state and order.variation == state["variation_id"]:
        if order.content() == state["content"]:
            return "repeat", {"by": "version and content", "version": order.variation}
        raise Wait("same_version_other_content", "variationID", str(order.variation),
                   f"Version {order.variation} was already taken with other content. A person has to say which is right.",
                   "person")
    return _post(conn, row, order, key, state, now)


def _post(conn, row, order, key, state, now):
    customer = conn.execute("SELECT * FROM customer WHERE id = ?", (order.customer_id,)).fetchone()
    if not customer:
        raise Wait("unknown_customer", "CustomerParty/PartyIDs/ID", order.customer_id,
                   f"Customer {order.customer_id} is not known yet.", "retry")
    before = {}
    if state:
        rows = conn.execute("SELECT * FROM line_state WHERE order_state_id = ?", (state["id"],))
        before = {r["line_no"]: r for r in rows}
    billed = {n: r for n, r in before.items() if r["shipped_qty"] > 0}
    lines = {n.number: n for n in order.lines}
    for number, old in billed.items():
        new = lines.get(number)
        if not new or new.shipped < old["shipped_qty"] or (new.item_id, new.unit, new.price_cents) != (
                old["item_id"], old["unit"], old["price_cents"]) or state["customer_id"] != order.customer_id:
            raise Wait("credit_note", f"Line {number}", "lower quantity, other price or other customer",
                       f"Line {number} is already billed and this version takes some of it back. It needs a credit note.",
                       "person")

    journal = []
    cost = 0
    for line in order.lines:
        item = conn.execute("SELECT * FROM item WHERE id = ?", (line.item_id,)).fetchone()
        if not item:
            raise Wait("unknown_item", "ItemID", line.item_id, f"Item {line.item_id} is not known yet.", "retry")
        more = line.shipped - (before[line.number]["shipped_qty"] if line.number in before else 0)
        if more <= 0:
            continue
        factor, rule_version = 1, None
        if line.unit != item["stock_unit"]:
            rule = conn.execute("SELECT * FROM unit_rule WHERE item_id = ? AND unit = ?",
                                (line.item_id, line.unit)).fetchone()
            if not rule:
                raise Wait("missing_rule", "ShippedQuantity unitCode", line.unit,
                           f"No rule for how many {item['unit_word']} are in a case.", "rule")
            factor, rule_version = rule["factor"], rule["version"]
        units = more * factor
        cost += units * item["cost_cents"]
        journal.append(("5000", units * item["cost_cents"], 0, line.item_id, None, rule_version))
        journal.append(("1300", 0, units * item["cost_cents"], line.item_id, units, rule_version))

    net = sum(n.shipped * n.price_cents for n in order.lines)
    tax = (net * customer["tax_bp"] + 5000) // 10000  # once on the whole order as shipped so far, half a cent up
    more_net = net - (state["billed_net_cents"] if state else 0)
    more_tax = tax - (state["billed_tax_cents"] if state else 0)
    if more_net < 0 or more_tax < 0:
        raise Wait("credit_note", "amount", str(more_net + more_tax),
                   "This version bills less than is already billed. It needs a credit note.", "person")
    if more_net or more_tax:
        journal = [("1100", more_net + more_tax, 0, None, None, None), ("4000", 0, more_net, None, None, None),
                   ("2200", 0, more_tax, None, None, None), *journal]
    journal = [j for j in journal if j[1] or j[2] or j[4]]

    values = (order.variation, order.content(), order.customer_id, net, tax)
    if state:
        state_id = state["id"]
        conn.write("UPDATE order_state SET variation_id = ?, content = ?, customer_id = ?, billed_net_cents = ?,"
                   " billed_tax_cents = ? WHERE id = ?", (*values, state_id))
        conn.write("DELETE FROM line_state WHERE order_state_id = ?", (state_id,))
    else:
        state_id = conn.write(
            "INSERT INTO order_state (tenant, accounting_entity, location, document_type, document_id, revision,"
            " variation_id, content, customer_id, billed_net_cents, billed_tax_cents)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (*key, *values)).lastrowid
    for line in order.lines:
        conn.write("INSERT INTO line_state VALUES (?, ?, ?, ?, ?, ?)",
                   (state_id, line.number, line.item_id, line.unit, line.price_cents, line.shipped))
    if not journal:
        return ("unchanged" if net or any(n.shipped for n in order.lines) else "entered"), None

    entry_id = conn.execute("SELECT coalesce(max(id), 0) + 1 FROM journal_entry").fetchone()[0]
    for account, debit, credit, item_id, units, rule_version in journal:
        conn.write("INSERT INTO journal_line (entry_id, account, debit_cents, credit_cents, item_id, units,"
                   " rule_version) VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (entry_id, account, debit, credit, item_id, units, rule_version))
    conn.write("INSERT INTO journal_entry VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
               (entry_id, key[0], key[1], key[2], order.document_id, order.variation, row["id"], now))
    return "posted", None


def retry_due(conn, now):
    """Up to three more tries for a message that waits for a customer or an item."""
    while True:
        due = conn.execute("SELECT id, next_try_at FROM inbox WHERE waits_for = 'retry' AND next_try_at <= ?"
                           " ORDER BY next_try_at, id LIMIT 1", (now,)).fetchone()
        if not due:
            return
        process(conn, due["id"], due["next_try_at"], retry=True)


def send_again(conn, now):
    for row in conn.execute("SELECT id FROM inbox WHERE waits_for = 'rule' ORDER BY id").fetchall():
        process(conn, row["id"], now, again=True)


def approve_rule(conn, factor, proposed_by, approved_by, at):
    if proposed_by == approved_by:
        raise Refused("A rule is approved by another person than the one who proposed it.")
    if not isinstance(factor, int) or not 0 < factor <= 1000:
        raise Refused("A case holds a whole number of units, from 1 to 1000.")
    try:
        conn.execute("INSERT INTO unit_rule VALUES (?, ?, 1, ?, ?, ?, ?)",
                     (RULE_ITEM, RULE_UNIT, factor, proposed_by, approved_by, at))
    except sqlite3.IntegrityError:
        raise Refused("This rule is already approved.") from None
    send_again(conn, at)


def resume(conn):
    """After a stop: process what is still unprocessed, and send in again what an approved rule was holding."""
    for row in conn.execute("SELECT id FROM inbox WHERE state = 'new' ORDER BY id").fetchall():
        process(conn, row["id"])
    rule = conn.execute("SELECT valid_from FROM unit_rule").fetchone()
    if rule:
        send_again(conn, rule["valid_from"])


def confirm_bod(row, wait, now):
    """The answer an application writes when it cannot take a document."""
    ET.register_namespace("", xmlmsg.NS)

    def add(parent, tag, text=None):
        node = ET.SubElement(parent, f"{{{xmlmsg.NS}}}{tag}")
        node.text = text
        return node

    root = ET.Element(f"{{{xmlmsg.NS}}}ConfirmBOD")
    area = add(root, "ApplicationArea")
    add(add(area, "Sender"), "LogicalID", "lid://demo.ledger.1")
    add(area, "CreationDateTime", now)
    try:
        answered = xmlmsg.parse(bytes(row["body"])).bod_id.replace("verb=Sync", "verb=Confirm") + "&sequence=1"
    except xmlmsg.Broken:
        answered = f"infor-nid:DEMO:unread:{row['id']}?ConfirmBOD&verb=Confirm"
    add(area, "BODID", answered)
    data = add(root, "DataArea")
    add(data, "Confirm")
    bod = add(data, "BOD")
    original = add(bod, "Header")
    add(original, "OriginalMessageID", row["message_id"])
    add(original, "OriginalDocumentID", row["document_id"])
    add(original, "OriginalVariationID", row["variation_id"])
    failure = add(bod, "BODFailureMessage")
    add(failure, "ReasonCode", wait.reason)
    add(failure, "Field", wait.field)
    add(failure, "Value", wait.value)
    add(failure, "Description", wait.text)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode")
