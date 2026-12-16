from __future__ import annotations

import hashlib
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from channelhub import config, db, jobs

BURST_SKU = "LMP-101"
BURST_STOCK = 10


class BadSignature(Exception):
    pass


def sign(body: bytes) -> str:
    return hmac.new(config.webhook_secret().encode(), body, hashlib.sha256).hexdigest()


def place_order(conn, sid: str, channel: str, order_id: str, sku: str, qty: int) -> dict[str, Any]:
    """Record one order and decrement stock atomically; the same order id is a no-op."""
    created = conn.execute(
        """INSERT INTO orders (sid, channel, order_id, sku, qty, status)
           VALUES (%s, %s, %s, %s, %s, 'pending')
           ON CONFLICT (sid, channel, order_id) DO NOTHING RETURNING id""",
        (sid, channel, order_id, sku, qty),
    ).fetchone()
    if created is None:
        row = conn.execute(
            "SELECT status, reason FROM orders WHERE sid=%s AND channel=%s AND order_id=%s",
            (sid, channel, order_id),
        ).fetchone()
        return {"order_id": order_id, "duplicate": True, **row}
    left = conn.execute(
        """UPDATE products SET qty = qty - %s, version = version + 1
           WHERE sid=%s AND sku=%s AND qty >= %s RETURNING qty""",
        (qty, sid, sku, qty),
    ).fetchone()
    if left is None:
        known = conn.execute(
            "SELECT qty FROM products WHERE sid=%s AND sku=%s", (sid, sku)
        ).fetchone()
        reason = "unknown sku" if known is None else f"insufficient stock ({known['qty']} left)"
        status = "rejected"
    else:
        status, reason = "accepted", None
    conn.execute("UPDATE orders SET status=%s, reason=%s WHERE id=%s", (status, reason, created["id"]))
    return {"order_id": order_id, "duplicate": False, "status": status, "reason": reason}


def receive_webhook(sid: str, channel: str, raw: bytes, signature: str) -> dict[str, Any]:
    if not hmac.compare_digest(sign(raw).encode(), (signature or "").encode()):
        raise BadSignature()
    event = json.loads(raw)
    with db.pool().connection() as conn:
        fresh = conn.execute(
            """INSERT INTO webhook_events (sid, event_id, channel) VALUES (%s, %s, %s)
               ON CONFLICT DO NOTHING RETURNING event_id""",
            (sid, event["event_id"], channel),
        ).fetchone()
        if fresh is None:
            return {"status": "duplicate", "event_id": event["event_id"], "processed": False}
        result = place_order(
            conn, sid, channel, event["order_id"], event["sku"], int(event["qty"])
        )
        if result["status"] == "accepted":
            jobs.enqueue(conn, sid, event["sku"])
        db.audit(conn, sid, "webhook", f"{channel} {event['order_id']} {result['status']}")
    return {"status": result["status"], "event_id": event["event_id"], "processed": True}


def send_webhook(sid: str, channel: str, sku: str, qty: int, mode: str) -> dict[str, Any]:
    """Build a signed event the way a channel would and deliver it to the receiver."""
    with db.pool().connection() as conn:
        last = conn.execute(
            "SELECT count(*) AS n FROM webhook_events WHERE sid=%s", (sid,)
        ).fetchone()["n"]
    n = last if mode == "duplicate" else last + 1
    body = json.dumps(
        {"event_id": f"evt-{n:04d}", "order_id": f"{channel[:3].upper()}-{1000 + n}",
         "sku": sku, "qty": qty},
        sort_keys=True,
    ).encode()
    signature = sign(body)
    if mode == "bad_signature":
        signature = "0" * 64
    try:
        out = receive_webhook(sid, channel, body, signature)
        code = 200
    except BadSignature:
        out, code = {"status": "refused", "reason": "signature does not match"}, 401
    return {"http_status": code, "signature": signature[:16] + "...", "body": json.loads(body), **out}


def run_burst(sid: str) -> dict[str, Any]:
    with db.pool().connection() as conn:
        conn.execute(
            "UPDATE products SET qty=%s WHERE sid=%s AND sku=%s", (BURST_STOCK, sid, BURST_SKU)
        )
        run = conn.execute(
            "SELECT count(*) AS n FROM audit WHERE sid=%s AND kind='burst'", (sid,)
        ).fetchone()["n"]
        db.audit(conn, sid, "burst", f"restocked {BURST_SKU} to {BURST_STOCK}, 16 orders from 2 channels")
    quantities = [1, 2, 1, 1, 2, 1, 1, 2, 1, 1, 2, 1, 1, 2, 1, 1]
    plan = [
        ("meridian" if i % 2 == 0 else "birchline", f"B{run + 1}-{i + 1:02d}", q)
        for i, q in enumerate(quantities)
    ]

    def one(item: tuple[str, str, int]) -> dict[str, Any]:
        channel, order_id, qty = item
        with db.pool().connection() as conn:
            res = place_order(conn, sid, channel, order_id, BURST_SKU, qty)
        return {"channel": channel, "qty": qty, **res}

    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(one, plan))
    with db.pool().connection() as conn:
        remaining = conn.execute(
            "SELECT qty FROM products WHERE sid=%s AND sku=%s", (sid, BURST_SKU)
        ).fetchone()["qty"]
        queued = jobs.enqueue(conn, sid, BURST_SKU)
    accepted = [r for r in results if r["status"] == "accepted"]
    rejected = [r for r in results if r["status"] == "rejected"]
    return {
        "sku": BURST_SKU,
        "starting_stock": BURST_STOCK,
        "orders": len(results),
        "units_requested": sum(r["qty"] for r in results),
        "units_accepted": sum(r["qty"] for r in accepted),
        "orders_rejected": len(rejected),
        "remaining": remaining,
        "sync_jobs_queued": queued,
        "results": results,
    }


def inventory_view(sid: str) -> dict[str, Any]:
    with db.pool().connection() as conn:
        prods = conn.execute(
            "SELECT sku, title, qty FROM products WHERE sid=%s ORDER BY sku", (sid,)
        ).fetchall()
        orders = conn.execute(
            """SELECT channel, order_id, sku, qty, status, reason FROM orders
               WHERE sid=%s ORDER BY id DESC LIMIT 30""",
            (sid,),
        ).fetchall()
        sums = conn.execute(
            """SELECT sku, channel, sum(qty) FILTER (WHERE status='accepted') AS accepted
               FROM orders WHERE sid=%s GROUP BY sku, channel""",
            (sid,),
        ).fetchall()
        audit = conn.execute(
            "SELECT kind, detail FROM audit WHERE sid=%s ORDER BY id DESC LIMIT 12", (sid,)
        ).fetchall()
    return {"products": prods, "orders": orders, "accepted_by_channel": sums, "audit": audit}


DRIFT_SQL = """
SELECT l.sku, l.channel, p.title, p.qty AS platform_qty, l.channel_qty,
       p.price_cents AS platform_price_cents, l.channel_price_cents
FROM listings l JOIN products p ON p.sid = l.sid AND p.sku = l.sku
WHERE l.sid=%s AND l.status='live'
  AND (l.channel_qty IS DISTINCT FROM p.qty OR l.channel_price_cents IS DISTINCT FROM p.price_cents)
ORDER BY l.sku, l.channel
"""


def detect_drift(sid: str) -> list[dict[str, Any]]:
    with db.pool().connection() as conn:
        rows = conn.execute(DRIFT_SQL, (sid,)).fetchall()
    for r in rows:
        kinds = []
        if r["channel_qty"] != r["platform_qty"]:
            kinds.append("quantity")
        if r["channel_price_cents"] != r["platform_price_cents"]:
            kinds.append("price")
        r["kinds"] = kinds
        r["oversell_risk"] = (r["channel_qty"] or 0) > r["platform_qty"]
    return rows


def simulate_drift(sid: str, channel: str, sku: str, delta_qty: int) -> None:
    with db.pool().connection() as conn:
        conn.execute(
            """UPDATE listings SET channel_qty = greatest(0, coalesce(channel_qty, 0) + %s)
               WHERE sid=%s AND sku=%s AND channel=%s AND status='live'""",
            (delta_qty, sid, sku, channel),
        )
        db.audit(conn, sid, "drift", f"{channel} {sku} changed by {delta_qty:+d} on the channel side")


def repair_drift(sid: str) -> int:
    drifted = detect_drift(sid)
    with db.pool().connection() as conn:
        for d in drifted:
            jobs.enqueue(conn, sid, d["sku"], [d["channel"]])
        db.audit(conn, sid, "repair", f"re-published {len(drifted)} drifted {'listing' if len(drifted) == 1 else 'listings'} from the platform")
    return len(drifted)
