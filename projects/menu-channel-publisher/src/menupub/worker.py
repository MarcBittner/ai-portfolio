"""Publishes menus to channels from a PostgreSQL job queue."""
import logging
import threading
import time

from . import db, rules

log = logging.getLogger("menupub.worker")
MAX_ATTEMPTS = 4


def enqueue(c, channel_id: int) -> None:
    c.execute("""INSERT INTO jobs (channel_id) VALUES (%s)
                 ON CONFLICT (channel_id) WHERE status IN ('queued','retrying')
                 DO UPDATE SET run_after = now()""", (channel_id,))


def note(c, job_id: int, message: str) -> None:
    c.execute("INSERT INTO job_events (job_id, message) VALUES (%s,%s)", (job_id, message))


def desired_menu(c, channel: dict) -> list[dict]:
    items = c.execute("SELECT * FROM items ORDER BY id").fetchall()
    short = {r["item_id"]: r["name"] for r in c.execute(
        "SELECT item_id, name FROM short_names WHERE channel_id = %s", (channel["id"],)).fetchall()}
    return rules.desired(items, channel, short)


def run_once() -> bool:
    """Take one due job. SKIP LOCKED lets several workers share the queue."""
    with db.LOCK, db.connect() as c:
        job = c.execute("""SELECT * FROM jobs WHERE status IN ('queued','retrying') AND run_after <= now()
                           ORDER BY run_after, id FOR UPDATE SKIP LOCKED LIMIT 1""").fetchone()
        if not job:
            return False
        channel = c.execute("SELECT * FROM channels WHERE id = %s", (job["channel_id"],)).fetchone()
        menu = desired_menu(c, channel)
        digest = rules.fingerprint(menu)
        attempt = job["attempts"] + 1

        def finish(status: str, error: str | None = None, item_id: int | None = None, delay: float = 0) -> None:
            c.execute("""UPDATE jobs SET status = %s, attempts = %s, error = %s, item_id = %s,
                         run_after = now() + make_interval(secs => %s) WHERE id = %s""",
                      (status, attempt, error, item_id, delay, job["id"]))
            log.info("job=%s channel=%r attempt=%s status=%s error=%r",
                     job["id"], channel["name"], attempt, status, error)

        if digest == channel["published_hash"]:
            note(c, job["id"], "Menu is identical to the last publish. Nothing sent.")
            finish("unchanged")
            return True
        long = rules.too_long(menu, channel["name_limit"])
        if long:
            error = f"\"{long['name']}\" is {len(long['name'])} characters; the limit is {channel['name_limit']}"
            note(c, job["id"], f"Attempt {attempt}: rejected. {error}. Not retried: the same data would fail again.")
            finish("failed", error, long["item_id"])
        elif job["attempts"] < channel["rate_limited_tries"] and attempt < MAX_ATTEMPTS:
            delay = rules.backoff_seconds(attempt)
            note(c, job["id"], f"Attempt {attempt}: channel answered 429 (rate limited). Retrying in {delay:g} s.")
            finish("retrying", "429 rate limited", delay=delay)
        else:
            for m in menu:
                c.execute("""INSERT INTO channel_menu (channel_id, item_id, name, price_cents, available)
                             VALUES (%(channel)s, %(item_id)s, %(name)s, %(price_cents)s, %(available)s)
                             ON CONFLICT (channel_id, item_id) DO UPDATE SET name = excluded.name,
                             price_cents = excluded.price_cents, available = excluded.available""",
                          {**m, "channel": channel["id"]})
            c.execute("UPDATE channels SET published_hash = %s WHERE id = %s", (digest, channel["id"]))
            note(c, job["id"], f"Attempt {attempt}: channel accepted {len(menu)} items.")
            finish("done")
    return True


def loop() -> None:
    while True:
        try:
            if not run_once():
                time.sleep(0.3)
            else:
                time.sleep(0.6)
        except Exception:
            log.exception("worker step failed")
            time.sleep(2)


def start() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    threading.Thread(target=loop, daemon=True).start()
