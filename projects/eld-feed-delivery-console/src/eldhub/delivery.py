"""Signed webhook delivery with retry, backoff and a dead-letter state."""
import hashlib
import hmac
import json

MAX_ATTEMPTS = 4
BACKOFF_SECONDS = (1, 2, 4)


def body_for(row: dict) -> bytes:
    data = {k: row[k] for k in ("carrier", "vehicle", "provider", "lat", "lon", "speed_mph", "odometer_miles",
                                "duty_status")}
    data["recorded_at"] = row["recorded_at"].isoformat()
    data["id"] = row["event_id"]
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def sign(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def receive(subscriber: dict, body: bytes, signature: str) -> int:
    """Stand-in for the customer's endpoint: checks the signature, or answers 503 while set to failing."""
    if subscriber["mode"] == "failing":
        return 503
    return 200 if hmac.compare_digest(sign(subscriber["secret"], body), signature) else 401


def deliver_batch(conn, size: int = 500) -> int:
    rows = conn.execute(
        "SELECT d.id, d.attempts, d.subscriber, r.* FROM deliveries d JOIN readings r USING (event_id) "
        "WHERE d.status = 'pending' AND d.next_attempt_at <= clock_timestamp() "
        "ORDER BY d.next_attempt_at, d.id LIMIT %s FOR UPDATE OF d SKIP LOCKED", (size,)).fetchall()
    if not rows:
        return 0
    subs = {s["name"]: s for s in conn.execute("SELECT * FROM subscribers").fetchall()}
    done, failed = [], []
    for row in rows:
        sub = subs[row["subscriber"]]
        body = body_for(row)
        code = receive(sub, body, sign(sub["secret"], body))
        attempts = row["attempts"] + 1
        if code == 200:
            done.append((attempts, row["id"]))
        else:
            dead = attempts >= MAX_ATTEMPTS
            wait = 0 if dead else BACKOFF_SECONDS[attempts - 1]
            failed.append(("dead" if dead else "pending", attempts, wait, f"HTTP {code}", row["id"]))
    with conn.cursor() as cur:
        cur.executemany("UPDATE deliveries SET status='delivered', attempts=%s, delivered_at=clock_timestamp(), "
                        "last_error=NULL WHERE id=%s", done)
        cur.executemany("UPDATE deliveries SET status=%s, attempts=%s, "
                        "next_attempt_at=clock_timestamp() + make_interval(secs => %s), last_error=%s WHERE id=%s",
                        failed)
    return len(rows)


def replay_dead(conn, subscriber: str) -> int:
    return conn.execute("UPDATE deliveries SET status='pending', attempts=0, next_attempt_at=clock_timestamp() "
                        "WHERE subscriber=%s AND status='dead'", (subscriber,)).rowcount
