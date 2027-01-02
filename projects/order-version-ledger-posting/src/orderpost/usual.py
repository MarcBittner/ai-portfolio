"""The usual way, set up properly, for comparison: repeats are known by message id, messages are taken as
they arrive, and each one posts the difference to the one before. Same rules, same transaction."""

from . import engine, xmlmsg


class Usual:
    def __init__(self, conn):
        self.conn = conn
        self.last = {}  # order -> what the message before it said

    def deliver(self, delivery):
        inbox_id = engine.receive(self.conn, delivery)
        self.process(inbox_id)

    def process(self, inbox_id):
        conn = self.conn
        row = conn.execute("SELECT * FROM inbox WHERE id = ?", (inbox_id,)).fetchone()
        order = xmlmsg.parse(bytes(row["body"]))
        key = (order.location, order.document_id)
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM inbox WHERE message_id = ? AND id < ? AND state <> 'new'",
                        (row["message_id"], inbox_id)).fetchone():
            self._done(inbox_id, "repeat", None)
            return
        figures = self._figures(order)
        if figures is None:
            self._done(inbox_id, "waiting", "rule")
            return
        before = self.before(key)
        more = [a - b for a, b in zip(figures, before)]
        owed, sales, tax, cost, units = more
        if any(more):
            entry = conn.execute("SELECT coalesce(max(id), 0) + 1 FROM journal_entry").fetchone()[0]
            for account, amount, pieces in (("1100", owed, None), ("4000", -sales, None), ("2200", -tax, None),
                                            ("5000", cost, None), ("1300", -cost, units)):
                conn.write("INSERT INTO journal_line (entry_id, account, debit_cents, credit_cents, units)"
                           " VALUES (?, ?, ?, ?, ?)", (entry, account, max(amount, 0), max(-amount, 0), pieces))
            conn.write("INSERT INTO journal_entry VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (entry, row["tenant"], order.accounting_entity, order.location, order.document_id,
                        order.variation, inbox_id, row["received_at"]))
        # The figures of each message taken are kept in the database, so that a stop loses nothing.
        conn.write("UPDATE inbox SET detail = ? WHERE id = ?", (",".join(map(str, figures)), inbox_id))
        self._done(inbox_id, "posted", None)

    def before(self, key):
        row = self.conn.execute("SELECT detail FROM inbox WHERE location = ? AND document_id = ? AND state = 'posted'"
                                " ORDER BY taken_seq DESC LIMIT 1", key).fetchone()
        return [int(x) for x in row["detail"].split(",")] if row else [0, 0, 0, 0, 0]

    def _figures(self, order):
        customer = self.conn.execute("SELECT tax_bp FROM customer WHERE id = ?", (order.customer_id,)).fetchone()
        net = cost = units = 0
        for line in order.lines:
            item = self.conn.execute("SELECT * FROM item WHERE id = ?", (line.item_id,)).fetchone()
            factor = 1
            if line.shipped and line.unit != item["stock_unit"]:
                rule = self.conn.execute("SELECT factor FROM unit_rule WHERE item_id = ?", (line.item_id,)).fetchone()
                if not rule:
                    return None
                factor = rule["factor"]
            net += line.shipped * line.price_cents
            units += line.shipped * factor
            cost += line.shipped * factor * item["cost_cents"]
        tax = (net * customer["tax_bp"] + 5000) // 10000
        return [net + tax, net, tax, cost, units]

    def _done(self, inbox_id, state, waits_for):
        self.conn.write("UPDATE inbox SET state = ?, waits_for = ?, taken_seq ="
                        " (SELECT coalesce(max(taken_seq), 0) + 1 FROM inbox) WHERE id = ?",
                        (state, waits_for, inbox_id))
        self.conn.stop_point()
        self.conn.execute("COMMIT")

    def approve_rule(self, factor, at):
        self.conn.execute("INSERT INTO unit_rule VALUES ('HS-500', 'CS', 1, ?, 'a', 'b', ?)", (factor, at))
        self.send_again()

    def send_again(self):
        for row in self.conn.execute("SELECT id FROM inbox WHERE waits_for = 'rule' ORDER BY id").fetchall():
            self.process(row["id"])

    def resume(self):
        for row in self.conn.execute("SELECT id FROM inbox WHERE state = 'new' ORDER BY id").fetchall():
            self.process(row["id"])
        if self.conn.execute("SELECT 1 FROM unit_rule").fetchone():
            self.send_again()
