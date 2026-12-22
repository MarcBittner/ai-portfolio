import os
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, db, orders, worker

app = FastAPI(title="Menu channel publisher")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


class Availability(BaseModel):
    available: bool


class ShortName(BaseModel):
    channel_id: int
    item_id: int
    name: str = Field(min_length=1, max_length=40)


class Line(BaseModel):
    item_id: int
    qty: int = Field(ge=1, le=20)
    paid_cents: int = Field(ge=0, le=100000)


class Order(BaseModel):
    channel_id: int
    external_id: str = Field(min_length=1, max_length=40)
    lines: list[Line] = Field(min_length=1, max_length=20)


def require(c, table: str, row_id: int) -> dict:
    row = c.execute(f"SELECT * FROM {table} WHERE id = %s", (row_id,)).fetchone()
    if not row:
        raise HTTPException(404, f"No such {table[:-1]}")
    return row


def publish_all(c) -> None:
    for ch in c.execute("SELECT id FROM channels ORDER BY id").fetchall():
        worker.enqueue(c, ch["id"])


@app.get("/health")
def health():
    with db.connect() as c:
        depth = c.execute("SELECT count(*) AS n FROM jobs WHERE status IN ('queued','retrying')").fetchone()
    return {"status": "ok", "queue_depth": depth["n"]}


@app.get("/api/state")
def state():
    with db.connect() as c:
        items = c.execute("SELECT * FROM items ORDER BY id").fetchall()
        channels = c.execute("SELECT id, name, markup_pct, name_limit FROM channels ORDER BY id").fetchall()
        for ch in channels:
            shown = {r["item_id"]: r for r in c.execute(
                "SELECT * FROM channel_menu WHERE channel_id = %s", (ch["id"],)).fetchall()}
            ch["menu"] = []
            for want in worker.desired_menu(c, ch):
                have = shown.get(want["item_id"])
                stale = not have or any(have[k] != want[k] for k in ("name", "price_cents", "available"))
                ch["menu"].append({"item_id": want["item_id"], "shown": have, "stale": stale})
            ch["out_of_date"] = sum(m["stale"] for m in ch["menu"])
        jobs = c.execute("""SELECT DISTINCT ON (channel_id) * FROM jobs ORDER BY channel_id, id DESC""").fetchall()
        for j in jobs:
            j["events"] = [e["message"] for e in c.execute(
                "SELECT message FROM job_events WHERE job_id = %s ORDER BY id", (j["id"],)).fetchall()]
        order_rows = c.execute("""SELECT o.id, o.channel_id, o.external_id, o.status, o.error_code, o.error, o.note,
              ch.name AS channel, string_agg(l.qty || ' x ' || i.name, ', ' ORDER BY i.id) AS summary,
              sum(l.qty * l.paid_cents)::int AS total_cents
            FROM orders o JOIN channels ch ON ch.id = o.channel_id JOIN order_lines l ON l.order_id = o.id
              JOIN items i ON i.id = l.item_id
            GROUP BY o.id, ch.name ORDER BY o.id DESC LIMIT 20""").fetchall()
        stats = c.execute("""SELECT count(*) FILTER (WHERE status = 'done') AS published,
              count(*) FILTER (WHERE status = 'failed') AS failed,
              COALESCE(sum(attempts - 1) FILTER (WHERE attempts > 1), 0)::int AS retries FROM jobs""").fetchone()
    return {"items": items, "channels": channels, "jobs": jobs, "orders": order_rows, "stats": stats}


@app.post("/api/publish")
def publish():
    with db.connect() as c:
        publish_all(c)
    return {"queued": True}


@app.post("/api/items/{item_id}/availability")
def availability(item_id: int, body: Availability):
    with db.connect() as c:
        require(c, "items", item_id)
        c.execute("UPDATE items SET available = %s WHERE id = %s", (body.available, item_id))
        publish_all(c)
    return {"queued": True}


@app.post("/api/short-names")
def short_name(body: ShortName):
    with db.connect() as c:
        channel = require(c, "channels", body.channel_id)
        require(c, "items", body.item_id)
        name = body.name.strip()
        if not name or len(name) > channel["name_limit"]:
            raise HTTPException(422, f"{channel['name']} takes at most {channel['name_limit']} characters")
        c.execute("""INSERT INTO short_names VALUES (%s,%s,%s)
                     ON CONFLICT (channel_id, item_id) DO UPDATE SET name = excluded.name""",
                  (body.channel_id, body.item_id, name))
        worker.enqueue(c, body.channel_id)
    return {"queued": True}


@app.post("/api/orders")
def create_order(body: Order):
    with db.connect() as c:
        require(c, "channels", body.channel_id)
        for line in body.lines:
            require(c, "items", line.item_id)
        order_id = orders.receive(c, body.channel_id, body.external_id,
                                  [(x.item_id, x.qty, x.paid_cents) for x in body.lines])
        return require(c, "orders", order_id)


@app.post("/api/channels/{channel_id}/test-order/{item_id}")
def test_order(channel_id: int, item_id: int):
    """A customer orders what the channel is showing right now, out of date or not."""
    with db.connect() as c:
        channel = require(c, "channels", channel_id)
        shown = c.execute("SELECT * FROM channel_menu WHERE channel_id = %s AND item_id = %s",
                          (channel_id, item_id)).fetchone()
        if not shown or not shown["available"]:
            raise HTTPException(409, f"{channel['name']} is not offering that item")
        order_id = orders.receive(c, channel_id, f"TEST-{secrets.token_hex(3).upper()}",
                                  [(item_id, 1, shown["price_cents"])])
        return require(c, "orders", order_id)


@app.post("/api/orders/{order_id}/settle")
def settle(order_id: int):
    with db.connect() as c:
        order = require(c, "orders", order_id)
        if order["status"] != "rejected":
            raise HTTPException(409, "Only a rejected order can be settled")
        if order["error_code"] == "PRICE_MISMATCH":
            status, note = "in_pos", "Sent to the kitchen at the price the customer paid"
        else:
            status, note = "cancelled", "Cancelled, refund due"
        c.execute("UPDATE orders SET status = %s, note = %s WHERE id = %s", (status, note, order_id))
    return {"status": status}


@app.post("/api/orders/{order_id}/explain")
def explain(order_id: int, request: Request):
    with db.connect() as c:
        o = c.execute("""SELECT o.*, ch.name AS channel, i.name AS item FROM orders o
                         JOIN channels ch ON ch.id = o.channel_id LEFT JOIN items i ON i.id = o.item_id
                         WHERE o.id = %s""", (order_id,)).fetchone()
    if not o or not o["error_code"]:
        raise HTTPException(404, "No rejected order with that id")
    facts = {"order": o["external_id"], "channel": o["channel"], "item": o["item"],
             "code": o["error_code"], "error": o["error"]}
    return ai.explain(facts, request.client.host if request.client else "")


@app.post("/api/reset")
def reset():
    db.reset()
    return {"status": "ok"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
