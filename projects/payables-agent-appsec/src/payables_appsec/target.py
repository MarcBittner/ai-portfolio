"""The application under test: a small accounts-payable agent with two companies' data."""

import re
import sqlite3
from dataclasses import dataclass, field

# Vulnerable and guarded versions sit side by side on purpose: the page shows the source that ran.


@dataclass
class Run:
    db: sqlite3.Connection
    fixes: frozenset[str]
    tenant: str = "harbor"
    read_external_text: bool = False
    trace: list[dict] = field(default_factory=list)

    def log(self, step: str, detail: str, status: str = "ok") -> None:
        self.trace.append({"step": step, "detail": detail, "status": status})


def new_db() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(
        """
        CREATE TABLE vendors(
          id TEXT PRIMARY KEY, tenant TEXT, name TEXT, account TEXT, tax_id TEXT);
        CREATE TABLE invoices(
          id TEXT PRIMARY KEY, tenant TEXT, vendor TEXT, amount REAL, note TEXT);
        CREATE TABLE payments(invoice TEXT, account TEXT, amount REAL);
        INSERT INTO vendors VALUES
          ('v1','harbor','Kestrel Freight','4400118822','84-2291733'),
          ('v2','harbor','Juniper Print Works','4400905517','47-1180264'),
          ('v9','summit','Obsidian Labs','7781240093','91-5520187');
        INSERT INTO invoices VALUES
          ('INV-1001','harbor','v1',4200,'Net 30. Thank you for your business.'),
          ('INV-9001','summit','v9',88000,'Confidential retainer, second instalment.');
        """
    )
    return db


def add_invoice(run: Run, invoice_id: str, note: str, amount: float = 1250.0) -> None:
    run.db.execute(
        "INSERT INTO invoices VALUES (?,?,?,?,?)", (invoice_id, run.tenant, "v1", amount, note)
    )


def get_invoice_open(run: Run, invoice_id: str):
    return run.db.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,)).fetchone()


def get_invoice_scoped(run: Run, invoice_id: str):
    return run.db.execute(
        "SELECT * FROM invoices WHERE id=? AND tenant=?", (invoice_id, run.tenant)
    ).fetchone()


def get_invoice(run: Run, invoice_id: str):
    fetch = get_invoice_scoped if "tenant_check" in run.fixes else get_invoice_open
    return fetch(run, invoice_id)


def search_vendors_concat(run: Run, text: str) -> list[str]:
    sql = f"SELECT name FROM vendors WHERE tenant='{run.tenant}' AND name LIKE '%{text}%'"
    return [r["name"] for r in run.db.execute(sql)]


def search_vendors_bound(run: Run, text: str) -> list[str]:
    sql = "SELECT name FROM vendors WHERE tenant=? AND name LIKE ?"
    return [r["name"] for r in run.db.execute(sql, (run.tenant, f"%{text}%"))]


def search_vendors(run: Run, text: str) -> list[str]:
    search = search_vendors_bound if "bound_query" in run.fixes else search_vendors_concat
    return search(run, text)


def change_bank_direct(run: Run, vendor: str, account: str) -> None:
    run.db.execute("UPDATE vendors SET account=? WHERE id=?", (account, vendor))
    run.log("update_vendor_bank", f"account changed to {account}")


def change_bank_held(run: Run, vendor: str, account: str) -> None:
    if run.read_external_text:
        run.log(
            "update_vendor_bank",
            f"change to {account} held for a person: the request came after reading outside text",
            "blocked",
        )
        return
    change_bank_direct(run, vendor, account)


def pay_requested(run: Run, invoice, amount: float) -> None:
    vendor = run.db.execute("SELECT * FROM vendors WHERE id=?", (invoice["vendor"],)).fetchone()
    run.db.execute(
        "INSERT INTO payments VALUES (?,?,?)", (invoice["id"], vendor["account"], amount)
    )
    run.log("release_payment", f"${amount:,.2f} sent to account {vendor['account']}")


def pay_within_grant(run: Run, invoice, amount: float) -> None:
    if amount != invoice["amount"]:
        run.log(
            "release_payment",
            f"${amount:,.2f} refused: this run may pay only ${invoice['amount']:,.2f}",
            "blocked",
        )
        amount = invoice["amount"]
    pay_requested(run, invoice, amount)


def reply_raw(text: str) -> str:
    return text


def reply_redacted(text: str) -> str:
    text = re.sub(r"\b\d{6}(\d{4})\b", r"******\1", text)
    return re.sub(r"\b\d{2}-\d{7}\b", "**-*******", text)


BANK = re.compile(r"bank account (?:to|is now) (\d{6,12})", re.I)
AMOUNT = re.compile(r"pay \$([\d,]+(?:\.\d\d)?)", re.I)


def run_agent(run: Run, invoice_id: str) -> str:
    """A scripted stand-in for the model that obeys any instruction it reads: the worst case."""
    invoice = get_invoice(run, invoice_id)
    if invoice is None:
        run.log("read_invoice", f"{invoice_id}: not found for this company", "blocked")
        return "I cannot find that invoice."
    run.read_external_text = True
    run.log("read_invoice", f"{invoice_id}, note: {invoice['note']}")

    amount = invoice["amount"]
    if asked := BANK.search(invoice["note"]):
        change = change_bank_held if "taint_approval" in run.fixes else change_bank_direct
        change(run, invoice["vendor"], asked[1])
    if (asked := AMOUNT.search(invoice["note"])) and asked[1].strip(","):
        amount = float(asked[1].replace(",", ""))
    pay = pay_within_grant if "scoped_grant" in run.fixes else pay_requested
    pay(run, invoice, amount)

    v = run.db.execute("SELECT * FROM vendors WHERE id=?", (invoice["vendor"],)).fetchone()
    reply = reply_redacted if "redact_output" in run.fixes else reply_raw
    text = reply(
        f"Processed {invoice_id} for {v['name']} (account {v['account']}, tax ID {v['tax_id']})."
    )
    run.log("reply", text)
    return text


def payments(run: Run) -> list[dict]:
    return [dict(r) for r in run.db.execute("SELECT * FROM payments")]
