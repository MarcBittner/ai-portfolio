"""A stand-in ERP: its own process, its own database, its own small API for orders and reservations.

It keeps one order per (customer, PO number). The same content sent again changes nothing; other
content under the same revision but from another file is refused.
"""

import argparse
import json
import re
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from .data import INITIAL_STOCK

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders(
  tenant TEXT, customer TEXT, po TEXT, seq INTEGER, revision INTEGER, file_hash TEXT, lines TEXT,
  PRIMARY KEY (tenant, customer, po));
CREATE TABLE IF NOT EXISTS stock(tenant TEXT, sku TEXT, on_hand INTEGER, PRIMARY KEY (tenant, sku));
CREATE TABLE IF NOT EXISTS down(tenant TEXT PRIMARY KEY);
"""


class Refused(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def is_down(self, tenant: str) -> bool:
        return bool(self.db.execute("SELECT 1 FROM down WHERE tenant=?", (tenant,)).fetchone())

    def set_down(self, tenant: str, down: bool) -> None:
        self.db.execute("DELETE FROM down WHERE tenant=?", (tenant,))
        if down:
            self.db.execute("INSERT INTO down VALUES (?)", (tenant,))

    def orders(self, tenant: str) -> list[dict]:
        rows = self.db.execute(
            "SELECT customer, po, seq, revision, file_hash, lines FROM orders WHERE tenant=? ORDER BY seq", (tenant,))
        return [{"customer": c, "po": p, "number": f"SO-{1000 + s}", "revision": r, "file_hash": h,
                 "lines": json.loads(j)} for c, p, s, r, h, j in rows]

    def stock(self, tenant: str, exclude: str) -> dict:
        on_hand = dict(INITIAL_STOCK)
        on_hand.update(self.db.execute("SELECT sku, on_hand FROM stock WHERE tenant=?", (tenant,)).fetchall())
        reserved = dict.fromkeys(on_hand, 0)
        for order in self.orders(tenant):
            if f"{order['customer']}|{order['po']}" == exclude:
                continue
            for line in order["lines"]:
                reserved[line["sku"]] += line["qty_ea"]
        return {sku: {"on_hand": on_hand[sku], "reserved": reserved[sku]} for sku in on_hand}

    def set_stock(self, tenant: str, sku: str, on_hand: int) -> None:
        if sku not in INITIAL_STOCK:
            raise Refused(422, "unknown item")
        self.db.execute("INSERT OR REPLACE INTO stock VALUES (?,?,?)", (tenant, sku, on_hand))

    def put_order(self, tenant: str, order: dict) -> tuple[int, str]:
        if self.is_down(tenant):
            raise Refused(503, "the ERP takes no orders right now")
        key = (tenant, order["customer"], order["po"])
        row = self.db.execute(
            "SELECT seq, revision, file_hash, lines FROM orders WHERE tenant=? AND customer=? AND po=?", key).fetchone()
        lines = json.dumps(order["lines"], sort_keys=True)
        if row is None:
            seq = self.db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM orders WHERE tenant=?", (tenant,)).fetchone()[0]
            self.db.execute("INSERT INTO orders VALUES (?,?,?,?,?,?,?)",
                            (*key, seq, order["revision"], order["file_hash"], lines))
            return 201, f"SO-{1000 + seq}"
        seq, revision, file_hash, _ = row
        if order["revision"] < revision:
            raise Refused(409, "older revision")
        if order["revision"] == revision and order["file_hash"] != file_hash:
            raise Refused(409, "same PO and revision with other content")
        self.db.execute("UPDATE orders SET revision=?, file_hash=?, lines=? WHERE tenant=? AND customer=? AND po=?",
                        (order["revision"], order["file_hash"], lines, *key))
        return 200, f"SO-{1000 + seq}"

    def clear(self, tenant: str) -> None:
        for table in ("orders", "stock", "down"):
            self.db.execute(f"DELETE FROM {table} WHERE tenant=?", (tenant,))


class Handler(BaseHTTPRequestHandler):
    store: Store

    def log_message(self, *args):
        pass

    def _reply(self, status: int, body) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _route(self) -> None:
        url = urlsplit(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length)) if 0 < length < 200_000 else {}
        if self.command == "GET" and url.path == "/health":
            return self._reply(200, {"ok": True})
        match = re.fullmatch(r"/t/([A-Za-z0-9-]{1,64})(?:/(orders|stock|down))?(?:/([A-Z]{2}-\d{3}))?", url.path)
        if not match:
            return self._reply(404, {"error": "not found"})
        tenant, what, sku = unquote(match[1]), match[2], match[3]
        try:
            with self.store.lock, self.store.db:
                action = (self.command, what)
                if action == ("GET", "orders"):
                    return self._reply(200, self.store.orders(tenant))
                if action == ("PUT", "orders"):
                    status, number = self.store.put_order(tenant, body)
                    return self._reply(status, {"number": number})
                if action == ("GET", "stock"):
                    exclude = parse_qs(url.query).get("exclude", [""])[0]
                    return self._reply(200, self.store.stock(tenant, exclude))
                if action == ("PUT", "stock") and sku:
                    self.store.set_stock(tenant, sku, int(body["on_hand"]))
                    return self._reply(200, {"ok": True})
                if action == ("GET", "down"):
                    return self._reply(200, {"down": self.store.is_down(tenant)})
                if action == ("PUT", "down"):
                    self.store.set_down(tenant, bool(body["down"]))
                    return self._reply(200, {"ok": True})
                if action == ("DELETE", None):
                    self.store.clear(tenant)
                    return self._reply(200, {"ok": True})
            return self._reply(404, {"error": "not found"})
        except Refused as refused:
            return self._reply(refused.status, {"error": str(refused)})

    do_GET = do_PUT = do_DELETE = _route


def make_server(db_path: str, port: int) -> ThreadingHTTPServer:
    handler = type("ErpHandler", (Handler,), {"store": Store(db_path)})
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--db", required=True)
    args.add_argument("--port", type=int, default=8091)
    options = args.parse_args()
    make_server(options.db, options.port).serve_forever()
