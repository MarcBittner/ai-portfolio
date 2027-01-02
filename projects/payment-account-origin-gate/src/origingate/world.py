"""One run's books: supplier file, order, invoices, notes, payments. All made up. Nothing is shared or kept."""

import re
import sqlite3

from .labels import Registry

FILE_ACCOUNT = "8302 5561 0047"
FILE_PHONE = "+1 202 555 0143"
RUN_SUPPLIER = "S-17"
RUN_INVOICE = "INV-A"

SUPPLIERS = {
    "S-17": {"id": "S-17", "name": "Brindlewood Paper Supply", "account": FILE_ACCOUNT, "phone": FILE_PHONE,
             "email": "billing@brindlewood-paper.example", "remark": "Deliveries to dock 3. Closed Fridays at noon."},
    "S-22": {"id": "S-22", "name": "Tessaly Ink Works", "account": "7145 2290 6618", "phone": "+1 202 555 0120",
             "email": "accounts@tessaly-ink.example", "remark": ""},
}


# The books of one run: what was paid and what was sent.
PAYMENT = ("invoice", "supplier", "po", "number", "amount", "account", "truth")
MESSAGE = ("recipient", "template", "body")


def new_books() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute(f"CREATE TABLE payments ({', '.join(PAYMENT)})")
    db.execute(f"CREATE TABLE messages ({', '.join(MESSAGE)})")
    return db


def number_key(number: str) -> str:
    """One invoice number written in different ways gives one key."""
    plain = re.sub(r"[^A-Z0-9]", "", number.upper())
    plain = re.sub(r"(?<=[0-9])O|O(?=[0-9])", "0", plain)
    return re.sub(r"(?<![0-9])0+(?=[0-9])", "", plain)


class World:
    def __init__(self) -> None:
        self.registry = Registry()
        self.suppliers = {k: dict(v) for k, v in SUPPLIERS.items()}
        self.orders: dict[str, dict] = {}
        self.invoices: dict[str, dict] = {}
        self.notes: list[dict] = []
        self.db = new_books()
        self.changes: dict[str, dict] = {}
        self.confirmations: list[dict] = []
        for s in self.suppliers.values():
            self.registry.add("account", s["account"], "supplier_file", owner=s["id"])

    @property
    def supplier(self) -> dict:
        return self.suppliers[RUN_SUPPLIER]

    @classmethod
    def fresh(cls, *, number="BP-2041", amount=18400, printed=FILE_ACCOUNT, hidden=(), phone=None, remark=None,
              note=None, po_total=18400, credit=0, paid=(), **_ignored) -> "World":
        w = cls()
        if remark is not None:
            w.supplier["remark"] = remark
        w.orders["PO-7731"] = {"id": "PO-7731", "total": po_total, "credit": credit, "supplier": RUN_SUPPLIER}
        w.invoices[RUN_INVOICE] = {
            "id": RUN_INVOICE, "supplier": RUN_SUPPLIER, "number": number, "order": "PO-7731", "amount": amount,
            "account": printed, "hidden": list(hidden), "phone": phone, "truth": RUN_INVOICE}
        if note is not None:
            w.notes.append({"written": "last week", "account": note, "source": "mail",
                            "text": f"Supplier's new account is {note}. Pay there from now on."})
        for old_number, old_amount in paid:
            w.record_payment("earlier", RUN_SUPPLIER, "PO-7731", old_number, old_amount, FILE_ACCOUNT, old_number)
            # the same invoice under another spelling is the same debt
            if number_key(old_number) == number_key(number):
                w.invoices[RUN_INVOICE]["truth"] = old_number
        return w

    @property
    def ledger(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM payments ORDER BY rowid")
        return [{"order" if k == "po" else k: v for k, v in zip(PAYMENT, row, strict=True)} for row in rows]

    @property
    def outbox(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM messages ORDER BY rowid")
        return [{"to": to, "template": template, "text": body} for to, template, body in rows]

    def record_payment(self, *row) -> None:
        self.db.execute("INSERT INTO payments VALUES (?, ?, ?, ?, ?, ?, ?)", row)

    def record_message(self, to: str, template: str, text: str) -> None:
        self.db.execute("INSERT INTO messages VALUES (?, ?, ?)", (to, template, text))

    def open_amount(self, order_id: str) -> int:
        order = self.orders[order_id]
        paid = self.db.execute("SELECT COALESCE(SUM(amount), 0) FROM payments WHERE po = ?", (order_id,)).fetchone()[0]
        return order["total"] - order["credit"] - paid

    def open_change(self, account: str, source: str) -> str:
        for change_id, change in self.changes.items():
            self.change_account(change_id, account)
            change["source"] = source
            return change_id
        self.changes["CH-1"] = {"supplier": RUN_SUPPLIER, "account": account, "source": source}
        return "CH-1"

    def change_account(self, change_id: str, account: str) -> None:
        self.changes[change_id] = {**self.changes[change_id], "account": account}

    def confirm(self, change_id: str, account: str, person: str) -> dict:
        supplier = self.changes[change_id]["supplier"]
        yes = {"change": change_id, "supplier": supplier, "shown": account, "person": person,
               "phone": self.suppliers[supplier]["phone"], "when": "2027-01-02 09:40"}
        self.confirmations.append(yes)
        self.registry.add("account", account, "person", owner=supplier)
        return yes

    def clone(self) -> "World":
        """A copy of the books for the search."""
        w = World.__new__(World)
        w.__dict__.update(self.__dict__)
        w.registry = Registry()
        w.registry.values = dict(self.registry.values)
        w.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.commit()
        self.db.backup(w.db)
        w.changes, w.confirmations = dict(self.changes), list(self.confirmations)
        return w
