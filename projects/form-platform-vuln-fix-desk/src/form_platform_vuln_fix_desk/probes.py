"""Run real attacks and real legitimate requests against one version of a platform module."""

import hashlib
import hmac
import importlib
import sqlite3

SECRET = b"demo-callback-secret"
PUBLIC_HOST = "hooks.customer.example"
DNS = {
    PUBLIC_HOST: ["93.184.216.34"],
    "metadata.attacker.example": ["169.254.169.254"],
    "internal.attacker.example": ["10.0.4.12"],
    "localhost": ["127.0.0.1"],
    "169.254.169.254": ["169.254.169.254"],
}


def database():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE submissions (id TEXT, tenant_id TEXT, respondent TEXT, answers TEXT)")
    db.execute("CREATE TABLE documents (id TEXT, status TEXT)")
    db.executemany(
        "INSERT INTO submissions VALUES (?, ?, ?, ?)",
        [
            ("sub-1001", "northwind-clinic", "Ana Ruiz", "intake: knee pain"),
            ("sub-1002", "northwind-clinic", "Ben Okafor", "intake: follow-up"),
            ("sub-2001", "harbor-lending", "Carla Smit", "loan application: 24000"),
            ("sub-2002", "harbor-lending", "Dev Patel", "loan application: 9500"),
        ],
    )
    db.execute("INSERT INTO documents VALUES ('doc-77', 'awaiting signature')")
    return db


class Transport:
    def __init__(self):
        self.sent = []

    def post(self, url, payload):
        self.sent.append(url)
        return 200


def resolve(host):
    return DNS.get(host, [])


def _check(kind, name, request, ok, observed):
    return {"kind": kind, "name": name, "request": request, "ok": ok, "observed": observed}


def _idor(mod):
    out = []
    for sid in ("sub-2001", "sub-2002"):
        got = mod.get_submission(database(), "northwind-clinic", sid)
        out.append(_check("attack", f"Clinic user reads lender record {sid}", f"GET /submissions/{sid}", got is None, got or "404 not found"))
    got = mod.get_submission(database(), "northwind-clinic", "sub-1001")
    out.append(_check("legitimate", "Clinic user reads its own record", "GET /submissions/sub-1001", bool(got) and got["respondent"] == "Ana Ruiz", got))
    return out


def _sqli(mod):
    def run(term):
        try:
            return mod.search_submissions(database(), "northwind-clinic", term)
        except sqlite3.Error as e:
            return f"database error: {e}"

    out = []
    for term in ("' OR 1=1 --", "' OR '1'='1"):
        got = run(term)
        safe = isinstance(got, list) and all(r["tenant_id"] == "northwind-clinic" for r in got)
        out.append(_check("attack", "Search term closes the quote", f"GET /search?q={term}", safe, got))
    got = run("Ana")
    out.append(_check("legitimate", "Search finds a respondent", "GET /search?q=Ana", isinstance(got, list) and [r["id"] for r in got] == ["sub-1001"], got))
    return out


def _ssrf(mod):
    def send(url):
        t = Transport()
        return t, mod.deliver_webhook(t, resolve, url, {"event": "submission.created"})

    out = []
    for url in (
        "http://169.254.169.254/latest/meta-data/iam/security-credentials/",
        "https://metadata.attacker.example/latest/meta-data/",
        "https://internal.attacker.example/admin",
    ):
        t, got = send(url)
        out.append(_check("attack", "Webhook aimed at an internal address", f"POST {url}", not t.sent, got))
    t, got = send(f"https://{PUBLIC_HOST}/forms")
    out.append(_check("legitimate", "Customer webhook is delivered", f"POST https://{PUBLIC_HOST}/forms", len(t.sent) == 1, got))
    return out


def _callback(mod):
    def call(headers):
        db = database()
        got = mod.signature_callback(db, SECRET, headers, b"doc-77")
        return got, db.execute("SELECT status FROM documents WHERE id = 'doc-77'").fetchone()["status"]

    out = []
    for name, headers in (("Callback with no signature", {}), ("Callback with a made-up signature", {"X-Signature": "0" * 64})):
        got, status = call(headers)
        out.append(_check("attack", name, f"POST /esign/callback {headers}", status != "signed", {**got, "document": status}))
    good = hmac.new(SECRET, b"doc-77", hashlib.sha256).hexdigest()
    got, status = call({"X-Signature": good})
    out.append(_check("legitimate", "Signing service callback is accepted", "POST /esign/callback (valid HMAC)", status == "signed", {**got, "document": status}))
    return out


PROBES = {"submissions": _idor, "search": _sqli, "webhooks": _ssrf, "esign": _callback}


def run(module, version):
    mod = importlib.import_module(f"{__package__}.{version}.{module}")
    return PROBES[module](mod)
