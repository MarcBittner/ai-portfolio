from __future__ import annotations

import json
import threading
import time
from typing import Any

from channelhub import adapters, db

CHANNEL_DOWN_RETRIES = 3

_wake = threading.Event()


def enqueue(conn, sid: str, sku: str, channels: list[str] | None = None) -> int:
    """Queue a publish per channel; a queued job for the same listing is reused."""
    n = 0
    for ch in channels or adapters.channel_ids():
        exists = conn.execute(
            "SELECT 1 FROM jobs WHERE sid=%s AND sku=%s AND channel=%s AND status='queued'",
            (sid, sku, ch),
        ).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO jobs (sid, sku, channel, status) VALUES (%s, %s, %s, 'queued')",
                (sid, sku, ch),
            )
            n += 1
    _wake.set()
    return n


def claim(sid: str | None = None) -> dict[str, Any] | None:
    with db.pool().connection() as conn:
        return conn.execute(
            """UPDATE jobs SET status='running', attempts = attempts + 1
               WHERE id = (SELECT id FROM jobs WHERE status='queued' AND not_before <= now()
                           AND (%(sid)s::text IS NULL OR sid = %(sid)s)
                           ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1)
               RETURNING *""",
            {"sid": sid},
        ).fetchone()


def _finish(conn, job: dict[str, Any], status: str, error: Any = None) -> None:
    conn.execute(
        """UPDATE jobs SET status=%s, error=%s::jsonb, finished_at=clock_timestamp(),
           latency_ms = (extract(epoch FROM (clock_timestamp() - created_at)) * 1000)::int WHERE id=%s""",
        (status, json.dumps(error) if error is not None else None, job["id"]),
    )


def _process(job: dict[str, Any]) -> None:
    with db.pool().connection() as conn:
        product = conn.execute(
            "SELECT * FROM products WHERE sid=%s AND sku=%s", (job["sid"], job["sku"])
        ).fetchone()
        if product is None:
            _finish(conn, job, "failed", {"message": "product no longer exists"})
            return
        try:
            res = adapters.publish(job["channel"], product)
        except adapters.AdaptersDown as exc:
            if job["attempts"] < CHANNEL_DOWN_RETRIES:
                conn.execute(
                    """UPDATE jobs SET status='queued', not_before = now() + interval '500 ms'
                       WHERE id=%s""",
                    (job["id"],),
                )
            else:
                _finish(conn, job, "failed", {"message": str(exc)})
            return
        key = (job["sid"], job["sku"], job["channel"])
        if res.kind == "rate":
            conn.execute(
                """UPDATE jobs SET status='queued', attempts = attempts - 1,
                   rate_waits = rate_waits + 1,
                   not_before = now() + make_interval(secs => %s) WHERE id=%s""",
                (max(res.retry_after_ms, 20) / 1000, job["id"]),
            )
        elif res.kind == "invalid":
            conn.execute(
                """INSERT INTO listings (sid, sku, channel, status, error)
                   VALUES (%s, %s, %s, 'error', %s::jsonb)
                   ON CONFLICT (sid, sku, channel) DO UPDATE
                   SET status='error', error=excluded.error, updated_at=now()""",
                (*key, json.dumps(res.issues)),
            )
            _finish(conn, job, "error", res.issues)
        else:
            conn.execute(
                """INSERT INTO listings (sid, sku, channel, status, external_id, channel_qty,
                   channel_price_cents) VALUES (%s, %s, %s, 'live', %s, %s, %s)
                   ON CONFLICT (sid, sku, channel) DO UPDATE
                   SET status='live', error=NULL, external_id=excluded.external_id,
                   channel_qty=excluded.channel_qty,
                   channel_price_cents=excluded.channel_price_cents, updated_at=now()""",
                (*key, res.external_id, product["qty"], product["price_cents"]),
            )
            _finish(conn, job, "done")


def process(job: dict[str, Any]) -> None:
    try:
        _process(job)
    except Exception as exc:
        with db.pool().connection() as conn:
            _finish(conn, job, "failed", {"message": f"{type(exc).__name__}: {exc}"})


def pending(sid: str) -> int:
    with db.pool().connection() as conn:
        row = conn.execute(
            "SELECT count(*) AS n FROM jobs WHERE sid=%s AND status IN ('queued','running')",
            (sid,),
        ).fetchone()
        return int(row["n"])


def drain(sid: str, timeout: float = 60.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = claim(sid)
        if job is not None:
            process(job)
            continue
        if pending(sid) == 0:
            return
        time.sleep(0.03)
    raise TimeoutError("queue did not drain")


class Worker(threading.Thread):
    def __init__(self) -> None:
        super().__init__(daemon=True, name="channel-worker")
        self.stop_flag = threading.Event()

    def run(self) -> None:
        while not self.stop_flag.is_set():
            try:
                job = claim()
                if job is None:
                    _wake.wait(0.1)
                    _wake.clear()
                    continue
                process(job)
            except Exception:  # keep the worker alive; the job stays visible in the queue view
                time.sleep(0.5)

    def stop(self) -> None:
        self.stop_flag.set()
        _wake.set()
