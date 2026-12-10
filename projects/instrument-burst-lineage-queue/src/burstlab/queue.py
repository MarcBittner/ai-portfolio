"""Instrument results through a work queue, on SQLite with a simulated clock.

Redelivery, the unique key, the dead-letter state and the lineage rows are real SQL; time,
consumer crashes, publisher resends and database errors are simulated.
"""

import random
import sqlite3

MAX_ATTEMPTS = 5
REDELIVER_S = 20
SERVICE_S = 1
INSTRUMENTS = ["plate-reader", "sequencer", "hplc", "flow-cytometer"]

SCHEMA = """
CREATE TABLE msg (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, key TEXT NOT NULL, arrived INTEGER NOT NULL,
  ready_at INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'ready',
  attempts INTEGER NOT NULL DEFAULT 0,
  started INTEGER, bad INTEGER NOT NULL DEFAULT 0);
CREATE INDEX msg_claim ON msg(state, kind, ready_at, id);
CREATE TABLE result (key TEXT NOT NULL);
"""


def percentile(values: list[int], q: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def _traffic(burst: int, rng: random.Random, resend_pct: int) -> list[tuple[str, str, int, int]]:
    rows = []
    for n in range(burst):
        inst = INSTRUMENTS[n % len(INSTRUMENTS)]
        bad = 1 if n % 131 == 57 else 0
        row = ("instrument", f"{inst}/run-{n:05d}", n // 100, bad)
        rows.append(row)
        # Instrument gateways resend when they do not hear back in time.
        if rng.random() * 100 < resend_pct:
            rows.append((row[0], row[1], row[2] + 3, bad))
    rows += [("user", f"ui/request-{n:03d}", 1 + n * 2, 0) for n in range(40)]
    return sorted(rows, key=lambda r: r[2])


def run(burst=1200, consumers=8, ack_after_write=True, idempotent=True, separate_lanes=True,
        dead_letter=True, crash_pct=3, db_error_pct=5, resend_pct=5, seed=11) -> dict:
    rng = random.Random(seed)
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    if idempotent:
        db.execute("CREATE UNIQUE INDEX result_once ON result(key)")
    traffic = _traffic(burst, rng, resend_pct)
    busy: list[tuple[int, int, str]] = []
    blocked = crashes = retries = poison_tries = 0
    peak = now = i = 0
    lag = []
    # Without a dead-letter queue a bad file is retried forever, so the run needs a horizon.
    horizon = 900
    while now <= horizon:
        while i < len(traffic) and traffic[i][2] <= now:
            kind, key, at, bad = traffic[i]
            db.execute("INSERT INTO msg(kind,key,arrived,ready_at,bad) VALUES (?,?,?,?,?)",
                       (kind, key, at, at, bad))
            i += 1

        still = []
        for finishes, mid, outcome in busy:
            if finishes > now:
                still.append((finishes, mid, outcome))
                continue
            key, attempts = db.execute("SELECT key, attempts FROM msg WHERE id=?",
                                       (mid,)).fetchone()
            if outcome in ("poison", "error"):
                poison_tries += outcome == "poison"
                if dead_letter and attempts >= MAX_ATTEMPTS:
                    db.execute("UPDATE msg SET state='dead' WHERE id=?", (mid,))
                else:
                    retries += 1
                    delay = min(2 ** attempts, 30) if dead_letter else 1
                    db.execute("UPDATE msg SET state='ready', ready_at=? WHERE id=?",
                               (now + delay, mid))
                continue
            if outcome == "crash_before_write":
                crashes += 1
                if ack_after_write:
                    db.execute("UPDATE msg SET state='ready', ready_at=? WHERE id=?",
                               (now + REDELIVER_S, mid))
                else:
                    # Acked on receipt: the broker has already forgotten it.
                    db.execute("UPDATE msg SET state='acked' WHERE id=?", (mid,))
                continue
            try:
                db.execute("INSERT INTO result VALUES (?)", (key,))
            except sqlite3.IntegrityError:
                blocked += 1
            if outcome == "crash_after_write":
                crashes += 1
                if ack_after_write:
                    db.execute("UPDATE msg SET state='ready', ready_at=? WHERE id=?",
                               (now + REDELIVER_S, mid))
                    continue
            db.execute("UPDATE msg SET state='acked' WHERE id=?", (mid,))
        busy = still

        # With separate lanes, two consumers only ever take user-facing work.
        reserved = 2 if separate_lanes else 0
        busy_instrument = sum(
            1 for _, mid, _ in busy
            if db.execute("SELECT kind FROM msg WHERE id=?", (mid,)).fetchone()[0] == "instrument")
        while len(busy) < consumers:
            where = "state='ready' AND ready_at<=?"
            row = None
            if separate_lanes:
                row = db.execute(f"SELECT id, kind, bad FROM msg WHERE {where} AND kind='user' "
                                 "ORDER BY arrived, id LIMIT 1", (now,)).fetchone()
                if row is None and busy_instrument < consumers - reserved:
                    row = db.execute(
                        f"SELECT id, kind, bad FROM msg WHERE {where} AND kind='instrument' "
                        "ORDER BY ready_at, id LIMIT 1", (now,)).fetchone()
            else:
                row = db.execute(f"SELECT id, kind, bad FROM msg WHERE {where} "
                                 "ORDER BY ready_at, id LIMIT 1", (now,)).fetchone()
            if row is None:
                break
            mid, kind, bad = row
            db.execute("UPDATE msg SET state='unacked', attempts=attempts+1, "
                       "started=COALESCE(started, ?) WHERE id=?", (now, mid))
            busy_instrument += kind == "instrument"
            roll = rng.random() * 100
            if bad:
                outcome = "poison"
            elif roll < crash_pct:
                outcome = "crash_before_write" if rng.random() < 0.5 else "crash_after_write"
            elif roll < crash_pct + db_error_pct:
                outcome = "error"
            else:
                outcome = "ok"
            busy.append((now + SERVICE_S, mid, outcome))

        depth = db.execute("SELECT COUNT(*) FROM msg WHERE state='ready'").fetchone()[0]
        peak = max(peak, depth)
        if now % 10 == 0:
            oldest = db.execute("SELECT MIN(arrived) FROM msg WHERE state='ready'").fetchone()[0]
            lag.append({"t": now, "waiting": depth,
                        "oldest_s": 0 if oldest is None else now - oldest})
        if i == len(traffic) and not busy and not db.execute(
                "SELECT 1 FROM msg WHERE state IN ('ready','unacked') LIMIT 1").fetchone():
            break
        now += 1

    one = lambda sql: db.execute(sql).fetchone()[0]  # noqa: E731
    stored = one("SELECT COUNT(DISTINCT key) FROM result")
    duplicates = one("SELECT COUNT(*) FROM result") - stored
    lost = one(
        "SELECT COUNT(DISTINCT key) FROM msg m WHERE bad=0 AND state='acked' AND NOT EXISTS "
        "(SELECT 1 FROM result r WHERE r.key=m.key) AND NOT EXISTS "
        "(SELECT 1 FROM msg o WHERE o.key=m.key AND o.state!='acked')")
    waits = [r[0] for r in db.execute(
        "SELECT COALESCE(started, ?)-arrived FROM msg WHERE kind='user'", (now,))]
    out = {
        "sent": len({t[1] for t in traffic}), "stored": stored, "lost": lost,
        "duplicates": duplicates, "duplicates_blocked": blocked,
        "redeliveries_and_retries": retries,
        "consumer_crashes": crashes, "dead_lettered": one(
            "SELECT COUNT(DISTINCT key) FROM msg WHERE state='dead'"),
        "stuck_unprocessed": one("SELECT COUNT(*) FROM msg WHERE state IN ('ready','unacked')"),
        "wasted_tries_on_bad_files": poison_tries, "peak_queue_depth": peak,
        "user_p95_wait_s": percentile(waits, 0.95), "drained_in_s": min(now, horizon),
        "consumers": consumers, "lag": lag,
        "dead_letters": [
            {"run": k, "attempts": a, "reason": "result file failed validation" if b else
             "database error on every attempt"}
            for k, a, b in db.execute("SELECT key, MAX(attempts), MAX(bad) FROM msg "
                                      "WHERE state='dead' GROUP BY key ORDER BY key")],
    }
    db.close()
    return out


def diagnose(r: dict, settings: dict) -> list[dict]:
    """Findings from the numbers alone, worst first."""
    found = []
    if r["lost"]:
        found.append({"id": "ack_early", "fact": f"{r['lost']} results were lost",
                      "cause": "consumers ack on receipt, so a crash drops the message",
                      "fix": "ack after the database write"})
    if r["duplicates"]:
        found.append({"id": "no_idempotency", "fact": f"{r['duplicates']} duplicate results",
                      "cause": "resends and redeliveries write a second row",
                      "fix": "unique key on instrument and run id"})
    if r["user_p95_wait_s"] > 5:
        found.append({"id": "shared_queue",
                      "fact": f"user requests waited {r['user_p95_wait_s']} s at p95",
                      "cause": "user requests queue behind the instrument burst" if not
                      settings.get("separate_lanes") else "too few consumers for the load",
                      "fix": "give user work its own queue and consumers" if not
                      settings.get("separate_lanes") else "add consumers"})
    if r["stuck_unprocessed"] or (r["wasted_tries_on_bad_files"] and not
                                  settings.get("dead_letter")):
        found.append({"id": "poison_loop",
                      "fact": f"bad files used {r['wasted_tries_on_bad_files']} consumer tries",
                      "cause": "a file that can never parse is requeued forever",
                      "fix": "dead-letter it after five tries"})
    return found
