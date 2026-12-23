"""Receive, translate, match, check, post. Each step is recorded so support can see where an order stopped."""

import hashlib
import json
import time
from datetime import date

from psycopg.types.json import Jsonb

from . import db, erp, rules
from .connectors.mapping import translate

ATTEMPTS = 3
BACKOFF_SECONDS = 0.05


class Conflict(Exception):
    pass


class NotFound(Exception):
    pass


def log(c, tenant_id: str, order_id: int, step: str, detail: str) -> None:
    c.execute("INSERT INTO events (tenant_id, order_id, step, detail) VALUES (%s,%s,%s,%s)",
              (tenant_id, order_id, step, detail))


def deliver(tenant: dict, source: str, payload: dict, erp_mode: str = "ok") -> dict:
    tid = tenant["id"]
    order = translate(source, payload, tenant["overrides"])
    body_hash = hashlib.sha256(json.dumps(order.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()
    key = (tid, source, order.external_id, order.version)
    with db.tenant(tid) as c:
        # Serialises concurrent deliveries for one customer, so the ceiling check cannot race.
        c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (tid,))
        seen = c.execute("SELECT body_hash, order_id FROM inbox WHERE tenant_id=%s AND source=%s AND external_id=%s "
                         "AND version=%s", key).fetchone()
        if seen:
            if seen["body_hash"] != body_hash:
                raise Conflict(f"{order.external_id} revision {order.version} was already received with different "
                               "content. Send the change as a new revision.")
            log(c, tid, seen["order_id"], "duplicate", "Same message received again. Nothing changed.")
            return {"outcome": "duplicate", "order_id": seen["order_id"]}
        existing = c.execute("SELECT id, version FROM orders WHERE source=%s AND external_id=%s",
                             (source, order.external_id)).fetchone()
        if existing and order.version < existing["version"]:
            c.execute("INSERT INTO inbox VALUES (%s,%s,%s,%s,%s,%s)", (*key, body_hash, existing["id"]))
            log(c, tid, existing["id"], "stale", f"Revision {order.version} arrived after revision "
                                                 f"{existing['version']}. Ignored.")
            return {"outcome": "stale", "order_id": existing["id"]}

        known = c.execute("SELECT supplier_id FROM supplier_ids WHERE source=%s AND ref=%s",
                          (source, order.supplier_ref)).fetchone()
        by_tax = c.execute("SELECT id FROM suppliers WHERE tax_id=%s", (order.tax_id,)).fetchone()
        supplier_id = known["supplier_id"] if known else by_tax["id"] if by_tax else None
        how = f"Matched by its {source.upper()} number {order.supplier_ref}."
        if supplier_id and not known:
            c.execute("INSERT INTO supplier_ids VALUES (%s,%s,%s,%s)", (tid, source, order.supplier_ref, supplier_id))
            how = f"Matched by tax ID. Recorded {source.upper()} number {order.supplier_ref} for next time."

        contracts = {r["ref"]: r for r in c.execute("SELECT * FROM contracts").fetchall()}
        committed = {r["contract_ref"]: r["total"] for r in c.execute(
            "SELECT l.contract_ref, sum(l.amount) AS total FROM order_lines l JOIN orders o ON o.id = l.order_id "
            "WHERE o.status IN ('posted','waiting_retry') AND NOT (o.source=%s AND o.external_id=%s) "
            "GROUP BY 1", (source, order.external_id)).fetchall()}
        issues = rules.check(order, supplier_id, contracts, committed, date.today())
        status = "held" if issues else "waiting_retry"
        order_id = c.execute(
            """INSERT INTO orders (tenant_id, source, external_id, version, supplier_id, supplier_ref, supplier_name,
                 tax_id, currency, terms_days, status, issues, erp_mode)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (tenant_id, source, external_id) DO UPDATE SET
                 version=excluded.version, supplier_id=excluded.supplier_id, supplier_ref=excluded.supplier_ref,
                 supplier_name=excluded.supplier_name, tax_id=excluded.tax_id, currency=excluded.currency,
                 terms_days=excluded.terms_days, status=excluded.status, issues=excluded.issues,
                 erp_mode=excluded.erp_mode, erp_document=NULL
               RETURNING id""",
            (tid, source, order.external_id, order.version, supplier_id, order.supplier_ref, order.supplier_name,
             order.tax_id, order.currency, order.terms_days, status, Jsonb(issues), erp_mode)).fetchone()["id"]
        c.execute("DELETE FROM order_lines WHERE order_id=%s", (order_id,))
        for line in order.lines:
            c.execute("INSERT INTO order_lines VALUES (%s,%s,%s,%s,%s,%s)",
                      (tid, order_id, line.line_no, line.description, line.amount, line.contract_ref))
        c.execute("INSERT INTO inbox VALUES (%s,%s,%s,%s,%s,%s)", (*key, body_hash, order_id))
        log(c, tid, order_id, "received", f"Revision {order.version} translated to the common order format.")
        if supplier_id:
            log(c, tid, order_id, "supplier", how)
        for issue in issues:
            log(c, tid, order_id, "held", issue["message"])
    if issues:
        return {"outcome": "held", "order_id": order_id}
    return {"outcome": post_to_erp(tid, order_id), "order_id": order_id}


def post_to_erp(tid: str, order_id: int) -> str:
    with db.tenant(tid) as c:
        o = c.execute("SELECT * FROM orders WHERE id=%s FOR UPDATE", (order_id,)).fetchone()
        if o["status"] == "posted":
            return "posted"
        amount = c.execute("SELECT sum(amount) AS a FROM order_lines WHERE order_id=%s", (order_id,)).fetchone()["a"]
        key = f"{o['source']}:{o['external_id']}:r{o['version']}"
        for attempt in range(1, ATTEMPTS + 1):
            try:
                number, existed = erp.post(tid, key, amount, o["erp_mode"], attempt)
            except erp.Unavailable as exc:
                log(c, tid, order_id, "erp", f"Attempt {attempt} of {ATTEMPTS} failed: {exc}.")
                time.sleep(BACKOFF_SECONDS * 2 ** (attempt - 1))
                continue
            note = "it already had this order, so no second document was made" if existed else "created"
            log(c, tid, order_id, "posted", f"ERP document {number}: {note}.")
            c.execute("UPDATE orders SET status='posted', erp_document=%s WHERE id=%s", (number, order_id))
            return "posted"
        log(c, tid, order_id, "erp", "Stopped trying. The order is saved and can be retried.")
    return "waiting_retry"


def locked_order(c, order_id: int) -> dict:
    o = c.execute("SELECT * FROM orders WHERE id=%s FOR UPDATE", (order_id,)).fetchone()
    if not o:
        raise NotFound("No such order")
    return o


def retry(tid: str, order_id: int) -> str:
    with db.tenant(tid) as c:
        o = locked_order(c, order_id)
        if o["status"] != "waiting_retry":
            raise Conflict("Only an order waiting for the ERP can be retried.")
        # The person retrying has checked that the ERP is back.
        c.execute("UPDATE orders SET erp_mode='ok' WHERE id=%s", (order_id,))
        log(c, tid, order_id, "retry", "Retried by hand. Only the ERP step runs again.")
    return post_to_erp(tid, order_id)


def resolve(tid: str, order_id: int, action: str) -> str:
    with db.tenant(tid) as c:
        o = locked_order(c, order_id)
        if o["status"] != "held":
            raise Conflict("Only a held order can be approved or rejected.")
        if action == "reject":
            c.execute("UPDATE orders SET status='rejected' WHERE id=%s", (order_id,))
            log(c, tid, order_id, "rejected", "Rejected. Nothing was sent to the ERP.")
            return "rejected"
        blocked = [i for i in o["issues"] if i["code"] not in rules.WAIVABLE]
        if blocked:
            raise Conflict("This cannot be approved: " + blocked[0]["message"])
        codes = {i["code"] for i in o["issues"]}
        if "terms" in codes:
            terms = {r["terms_days"] for r in c.execute(
                "SELECT k.terms_days FROM order_lines l JOIN contracts k ON k.ref = l.contract_ref "
                "WHERE l.order_id=%s", (order_id,)).fetchall()}
            if len(terms) > 1:
                raise Conflict("The contracts on this order disagree on payment terms. Split the order.")
            c.execute("UPDATE orders SET terms_days=%s WHERE id=%s", (terms.pop(), order_id))
        for code in sorted(codes):
            log(c, tid, order_id, "approved", rules.WAIVABLE[code] + ".")
        c.execute("UPDATE orders SET status='waiting_retry', issues='[]', erp_mode='ok' WHERE id=%s", (order_id,))
    return post_to_erp(tid, order_id)
