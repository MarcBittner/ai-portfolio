"""Accept, queue, normalize, fan out. PostgreSQL is the queue: a batch is claimed and finished in one transaction."""
import hashlib
import json
import logging
import threading
import time

from psycopg.types.json import Jsonb

from . import adapters, db, delivery

MAX_EVENTS = 20_000
log = logging.getLogger(__name__)


class Full(RuntimeError):
    pass


class WorkerCrash(RuntimeError):
    pass


def event_key(spec: dict, payload: dict) -> str:
    try:
        return str(adapters.pick(payload, spec["fields"]["event_id"]))
    except adapters.BadPayload:
        return "sha256:" + hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def accept(conn, calls: list[tuple[str, dict]]) -> dict:
    """Store every payload before looking at it. A redelivered event id is counted, not stored twice."""
    if conn.execute("SELECT count(*) AS n FROM events").fetchone()["n"] + len(calls) > MAX_EVENTS:
        raise Full(f"the demo holds {MAX_EVENTS} events; press Reset demo")
    specs = {a["provider"]: a["spec"] for a in conn.execute("SELECT provider, spec FROM adapters").fetchall()}
    rows = [(p, event_key(specs[p], body), Jsonb(body)) for p, body in calls]
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO events (provider, event_key, payload) VALUES (%s,%s,%s) "
                        "ON CONFLICT DO NOTHING", rows)
        stored = cur.rowcount
    return {"received": len(calls), "stored": stored, "duplicates": len(calls) - stored}


def normalize_batch(conn, size: int = 500, crash: bool = False) -> int:
    events = conn.execute("SELECT id, provider, payload FROM events WHERE status='queued' ORDER BY id LIMIT %s "
                          "FOR UPDATE SKIP LOCKED", (size,)).fetchall()
    if not events:
        return 0
    specs = {a["provider"]: a for a in conn.execute("SELECT * FROM adapters").fetchall()}
    good, held = [], []
    for e in events:
        adapter = specs[e["provider"]]
        if not adapter["published"]:
            held.append((f"no published adapter for {e['provider']}", e["id"]))
            continue
        try:
            r = adapters.normalize(adapter["spec"], e["payload"])
        except adapters.BadPayload as ex:
            held.append((str(ex), e["id"]))
            continue
        good.append((e["id"], e["provider"], r["carrier"], r["vehicle"], r["recorded_at"], r["lat"], r["lon"],
                     r["speed_mph"], r["odometer_miles"], r["duty_status"]))
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO readings VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", good)
    if crash:
        raise WorkerCrash(f"worker died after writing {len(good)} readings and before committing")
    ids = [g[0] for g in good]
    conn.execute("UPDATE events SET status='normalized', reason=NULL WHERE id = ANY(%s)", (ids,))
    with conn.cursor() as cur:
        cur.executemany("UPDATE events SET status='held', reason=%s WHERE id=%s", held)
    # Consent is checked here, so a customer's queue never contains a carrier that did not opt in.
    conn.execute("INSERT INTO deliveries (subscriber, event_id) SELECT s.name, r.event_id FROM readings r "
                 "JOIN subscribers s ON r.carrier = ANY(s.consented) WHERE r.event_id = ANY(%s) "
                 "ORDER BY r.event_id ON CONFLICT DO NOTHING", (ids,))
    return len(events)


def drain() -> None:
    """Run queued events and due deliveries until nothing is ready."""
    for step in (normalize_batch, delivery.deliver_batch):
        while True:
            with db.connect() as c:
                if not step(c):
                    break


_paused_until = 0.0


def pause(seconds: float) -> None:
    global _paused_until
    _paused_until = time.monotonic() + seconds


def start_worker() -> None:
    def run():
        while True:
            try:
                busy = False
                if time.monotonic() >= _paused_until:
                    with db.connect() as c:
                        busy = bool(normalize_batch(c, 200))
                    with db.connect() as c:
                        busy = bool(delivery.deliver_batch(c, 400)) or busy
                time.sleep(0.05 if busy else 0.3)
            except Exception:
                log.exception("worker pass failed; the batch stays queued")
                time.sleep(1)

    threading.Thread(target=run, daemon=True).start()


def publish(conn, provider: str, spec: dict) -> int:
    """Publish a tested adapter and put that provider's held events back on the queue."""
    conn.execute("UPDATE adapters SET spec=%s, published=true, version=version+1 WHERE provider=%s",
                 (Jsonb(spec), provider))
    return conn.execute("UPDATE events SET status='queued', reason=NULL WHERE provider=%s AND status='held'",
                        (provider,)).rowcount


def contract_test(spec: dict, samples: list[tuple[dict, dict]]) -> list[dict]:
    adapters.check_spec(spec)
    out = []
    for payload, expected in samples:
        try:
            reading = adapters.normalize(spec, payload)
        except adapters.BadPayload as ex:
            out.append({"ok": False, "error": str(ex)})
            continue
        wrong = [f"{k} comes out {reading[k]:g}, the truck reported {v:g}" for k, v in expected.items()
                 if abs(reading[k] - v) > 0.5]
        out.append({"ok": False, "error": "; ".join(wrong)} if wrong else {"ok": True, "reading": reading})
    return out
