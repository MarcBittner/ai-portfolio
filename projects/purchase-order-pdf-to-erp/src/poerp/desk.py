"""The intake desk: one order per customer and PO number, kept with its revision and file hash.

The desk writes down what it is about to post before it posts, and the ERP takes the same order
twice without harm. So a crash between the two leaves a pending order that is simply posted again.
"""

import hashlib
import json
import os
import sqlite3
import threading

from . import rules
from .erpclient import ErpClient, ErpRefused, ErpUnavailable
from .pdfgen import make_pdf
from .reader import read

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders(tenant TEXT, key TEXT, record TEXT, PRIMARY KEY (tenant, key));
CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY, tenant TEXT, entry TEXT);
"""
MAX_ORDERS = 30
MAX_VISITS = 300


def line_changes(old: dict, new: dict) -> list[str]:
    """What differs between two readings of one PO, in words."""
    changes = []
    names = (("item", "item number"), ("qty", "quantity"), ("unit", "unit"), ("price", "price"))
    for n in range(max(len(old["lines"]), len(new["lines"]))):
        a = old["lines"][n] if n < len(old["lines"]) else None
        b = new["lines"][n] if n < len(new["lines"]) else None
        if a is None:
            changes.append(f"Line {n + 1}: added")
        elif b is None:
            changes.append(f"Line {n + 1}: removed")
        else:
            for field, name in names:
                before, after = (x[field]["text"] if x[field] else "empty" for x in (a, b))
                if before != after:
                    changes.append(f"Line {n + 1}: {name} {before} is now {after}")
    return changes


class Desk:
    def __init__(self, path: str, erp: ErpClient):
        self.erp = erp
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.lock = threading.RLock()

    # storage

    def _load(self, tenant: str, key: str) -> dict | None:
        row = self.db.execute("SELECT record FROM orders WHERE tenant=? AND key=?", (tenant, key)).fetchone()
        return json.loads(row[0]) if row else None

    def _save(self, tenant: str, record: dict) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO orders VALUES (?,?,?)",
                            (tenant, record["key"], json.dumps(record)))

    def order(self, tenant: str, key: str) -> dict:
        record = self._load(tenant, key)
        if record is None:
            raise KeyError(key)
        return record

    def orders(self, tenant: str) -> list[dict]:
        rows = self.db.execute("SELECT record FROM orders WHERE tenant=? ORDER BY rowid", (tenant,))
        return [json.loads(r[0]) for r in rows]

    def history(self, tenant: str) -> list[dict]:
        rows = self.db.execute("SELECT entry FROM log WHERE tenant=? ORDER BY id DESC LIMIT 8", (tenant,))
        return [json.loads(r[0]) for r in rows]

    def _log(self, tenant: str, outcome: dict) -> dict:
        with self.db:
            self.db.execute("INSERT INTO log(tenant, entry) VALUES (?,?)", (tenant, json.dumps(outcome)))
        self._drop_old_visits()
        return outcome

    # the flow

    def _free(self, tenant: str, key: str) -> dict:
        return {sku: s["on_hand"] - s["reserved"] for sku, s in self.erp.stock(tenant, key).items()}

    def _evaluate(self, tenant: str, record: dict) -> None:
        decisions = {int(n): a for n, a in record["decisions"].items()}
        record["result"] = rules.evaluate(record["doc"], self._free(tenant, record["key"]), decisions)

    def _payload(self, record: dict) -> dict:
        lines = [{"line": x["n"], "sku": x["sku"], "unit": x["unit"], "qty": x["send_qty"],
                  "price": x["send_price"], "qty_ea": x["qty_ea"]}
                 for x in record["result"]["lines"] if x["status"] == "clean"]
        doc = record["doc"]
        return {"customer": doc["customer"]["code"], "po": doc["po"]["text"], "revision": doc["revision"],
                "file_hash": record["file_hash"], "lines": lines}

    def _post(self, tenant: str, record: dict) -> None:
        payload = self._payload(record)
        if not payload["lines"] and not record["erp_number"]:
            record["pending"] = False
            self._save(tenant, record)
            return
        record["pending"] = True
        self._save(tenant, record)
        try:
            number = self.erp.put_order(tenant, payload)
        except ErpUnavailable:
            return
        except ErpRefused as refused:
            record["pending"], record["refused"] = False, str(refused)
            self._save(tenant, record)
            return
        if os.environ.get("POERP_CRASH_AFTER_ERP"):  # used by the restart test only
            os._exit(17)
        record["pending"], record["erp_number"] = False, number
        self._save(tenant, record)

    def flush(self, tenant: str) -> None:
        with self.lock:
            for record in self.orders(tenant):
                if record["pending"] and not self.erp.is_down(tenant):
                    self._evaluate(tenant, record)
                    self._post(tenant, record)

    def receive(self, tenant: str, mail: str, params: dict) -> dict:
        """Take in one mail: the PDF is written from `params`, then read like any other file."""
        pdf = make_pdf(params)
        file_hash = hashlib.sha256(pdf).hexdigest()
        doc = read(pdf)
        with self.lock:
            self.flush(tenant)
            whole = rules.evaluate(doc, {}, {})["held"] if doc["problem"] else None
            usable = doc["po"] and doc["customer"] and not whole
            key = f"{doc['customer']['code']}|{doc['po']['text']}" if usable else f"file|{file_hash[:12]}"
            existing = self._load(tenant, key)
            base = {"mail": mail, "params": params, "key": key, "hash": file_hash[:12], "changes": []}
            if existing:
                if existing["file_hash"] == file_hash:
                    return self._log(tenant, {**base, "outcome": "duplicate"})
                changes = line_changes(existing["doc"], doc)
                if doc["revision"] == existing["doc"]["revision"]:
                    return self._log(tenant, {**base, "outcome": "conflict", "changes": changes})
                if doc["revision"] < existing["doc"]["revision"]:
                    return self._log(tenant, {**base, "outcome": "old_revision", "changes": changes})
            record = {"key": key, "mail": mail, "params": params, "file_hash": file_hash, "doc": doc,
                      "decisions": {}, "erp_number": None, "pending": False, "refused": None, "changes": []}
            if existing:
                record["erp_number"] = existing["erp_number"]
                record["changes"] = line_changes(existing["doc"], doc)
                changed = {int(c.split()[1].rstrip(":")) for c in record["changes"]}
                record["decisions"] = {n: a for n, a in existing["decisions"].items() if int(n) not in changed}
            elif len(self.orders(tenant)) >= MAX_ORDERS:
                raise ValueError("This visit already holds 30 orders. Press Reset sample data.")
            self._evaluate(tenant, record)
            if record["result"]["held"]:
                if existing:  # keep the open order as it is rather than replace it with an unusable revision
                    return self._log(tenant, {**base, "outcome": "held_whole"})
                self._save(tenant, record)
                return self._log(tenant, {**base, "outcome": "held_whole"})
            self._post(tenant, record)
            outcome = "waiting" if record["pending"] else "revised" if existing else "posted"
            return self._log(tenant, {**base, "outcome": outcome, "changes": record["changes"]})

    def decide(self, tenant: str, key: str, n: int, action: str) -> dict:
        with self.lock:
            record = self.order(tenant, key)
            line = next((x for x in record["result"]["lines"] if x["n"] == n), None)
            if line is None or action not in {a["action"] for a in line["actions"]}:
                raise ValueError("That choice is not offered for this line.")
            record["decisions"][str(n)] = action
            self._evaluate(tenant, record)
            self._post(tenant, record)
            return record

    def _drop_old_visits(self) -> None:
        rows = self.db.execute("SELECT tenant FROM log GROUP BY tenant ORDER BY MAX(id) DESC LIMIT -1 OFFSET ?",
                               (MAX_VISITS,)).fetchall()
        for (tenant,) in rows:
            self.reset(tenant)

    def reset(self, tenant: str) -> None:
        with self.lock:
            with self.db:
                self.db.execute("DELETE FROM orders WHERE tenant=?", (tenant,))
                self.db.execute("DELETE FROM log WHERE tenant=?", (tenant,))
            self.erp.clear(tenant)
