"""One copy of the payment application. Run as: app.py STATE PORT NAME"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pymysql

STATE, PORT, NAME = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]


def connect():
    # The endpoint file plays the part of a database DNS name: failover rewrites it.
    port = int((STATE / "endpoint").read_text().split("=")[1])
    return pymysql.connect(host="127.0.0.1", port=port, user="shop", database="shop", autocommit=True,
                           connect_timeout=1, read_timeout=3, write_timeout=3)


def store(key, token, amount):
    """201 stored now, 200 this key was already stored, 503 not stored: send it again."""
    try:
        conn = connect()
        try:
            with conn.cursor() as cur:
                try:
                    cur.execute("INSERT INTO payments (idem_key, token, amount_cents) VALUES (%s, %s, %s)",
                                (key, token, amount))
                except pymysql.IntegrityError:
                    return 200, "already recorded"
            return 201, "recorded"
        finally:
            conn.close()
    except (pymysql.Error, OSError) as error:
        return 503, f"database unavailable: {error}"


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, text):
        body = json.dumps({"result": text, "server": NAME}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            conn = connect()
            conn.close()
        except (pymysql.Error, OSError):
            return self.reply(503, "database unavailable")
        self.reply(200, "ok")

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        key = self.headers.get("Idempotency-Key", "")
        try:
            data = json.loads(self.rfile.read(min(length, 1000)))
            token, amount = data["token"], int(data["amount_cents"])
        except (ValueError, KeyError, TypeError):
            return self.reply(422, "not a payment")
        # Only test tokens: this service never holds a card number.
        if len(key) != 36 or not str(token).startswith("tok_test_") or len(token) > 40 or not 0 < amount < 10**7:
            return self.reply(422, "not a payment")
        status, text = store(key, token, amount)
        if status == 503:
            print(f"{NAME} payment {key[:8]} not stored, {text}", flush=True)
        self.reply(status, text)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
