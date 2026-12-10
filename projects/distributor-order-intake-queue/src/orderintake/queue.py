"""The order queue, on SQLite, driven by a simulated clock so a run takes milliseconds.

Leases, retries with backoff, a dead-letter state and the unique key on the ERP side are real
SQL; only time, ERP errors and worker crashes are simulated.
"""

import random
import sqlite3

LEASE_S = 30
MAX_ATTEMPTS = 5
SERVICE_S = 2
EXISTING = {"Plumbing supply": 40, "Roofing supply": 40, "HVAC supply": 40}
NEW_CUSTOMER = "New electrical customer"

SCHEMA = """
CREATE TABLE jobs (
  id INTEGER PRIMARY KEY, customer TEXT NOT NULL, po TEXT NOT NULL,
  arrived INTEGER NOT NULL, ready_at INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'queued',
  attempts INTEGER NOT NULL DEFAULT 0, lease_until INTEGER, started INTEGER, done INTEGER);
CREATE INDEX jobs_claim ON jobs(state, customer, ready_at, id);
CREATE TABLE erp (customer TEXT NOT NULL, po TEXT NOT NULL);
"""

FIFO = ("SELECT id FROM jobs WHERE state='queued' AND ready_at<=:now "
        "ORDER BY arrived, id LIMIT 1")
# Fair: the customer with the fewest orders in flight goes next, oldest order first.
FAIR = """
SELECT j.id FROM jobs j WHERE j.state='queued' AND j.ready_at<=:now
ORDER BY (SELECT COUNT(*) FROM jobs r WHERE r.state='running' AND r.customer=j.customer),
         j.arrived, j.id
LIMIT 1"""


def _arrivals(burst: int) -> list[tuple[str, str, int]]:
    rows = [(NEW_CUSTOMER, f"NEW-{n:04d}", 0) for n in range(burst)]
    for k, (name, count) in enumerate(EXISTING.items()):
        rows += [(name, f"{name[:2].upper()}-{n:04d}", 1 + n * 3 + k) for n in range(count)]
    return sorted(rows, key=lambda r: r[2])


def percentile(values: list[int], q: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def run(burst=400, workers=8, fair=True, idempotent=True, erp_error_pct=10, crash_pct=3, seed=7):
    rng = random.Random(seed)
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    if idempotent:
        db.execute("CREATE UNIQUE INDEX erp_once ON erp(customer, po)")
    pending = _arrivals(burst)
    total = len(pending)
    busy: list[tuple[int, int, str]] = []  # (finishes_at, job id, outcome)
    retries = crashes = blocked = 0
    now, i = 0, 0
    while True:
        while i < total and pending[i][2] <= now:
            c, po, at = pending[i]
            db.execute("INSERT INTO jobs(customer, po, arrived, ready_at) VALUES (?,?,?,?)",
                       (c, po, at, at))
            i += 1

        still = []
        for finishes, job, outcome in busy:
            if finishes > now:
                still.append((finishes, job, outcome))
                continue
            customer, po, attempts = db.execute(
                "SELECT customer, po, attempts FROM jobs WHERE id=?", (job,)).fetchone()
            if outcome == "error":
                if attempts >= MAX_ATTEMPTS:
                    db.execute("UPDATE jobs SET state='dead' WHERE id=?", (job,))
                else:
                    retries += 1
                    db.execute("UPDATE jobs SET state='queued', ready_at=? WHERE id=?",
                               (now + 2 ** attempts, job))
                continue
            try:
                db.execute("INSERT INTO erp VALUES (?,?)", (customer, po))
            except sqlite3.IntegrityError:
                blocked += 1
            if outcome == "crash":
                # The ERP has the order but the worker died before saying so: the lease expires.
                crashes += 1
                continue
            db.execute("UPDATE jobs SET state='done', done=? WHERE id=?", (now, job))
        busy = still

        db.execute("UPDATE jobs SET state='queued', ready_at=? "
                   "WHERE state='running' AND lease_until<=?", (now, now))

        # A crashed worker is restarted at once, so capacity stays at `workers`.
        while len(busy) < workers:
            row = db.execute(FAIR if fair else FIFO, {"now": now}).fetchone()
            if not row:
                break
            job = row[0]
            db.execute(
                "UPDATE jobs SET state='running', attempts=attempts+1, lease_until=?, "
                "started=COALESCE(started, ?) WHERE id=?", (now + LEASE_S, now, job))
            roll = rng.random() * 100
            outcome = ("crash" if roll < crash_pct
                       else "error" if roll < crash_pct + erp_error_pct else "ok")
            busy.append((now + SERVICE_S, job, outcome))

        open_jobs = db.execute(
            "SELECT COUNT(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]
        if i == total and not open_jobs:
            break
        now += 1

    customers = []
    for name in [NEW_CUSTOMER, *EXISTING]:
        waits = [r[0] for r in db.execute(
            "SELECT started-arrived FROM jobs WHERE customer=?", (name,))]
        customers.append({"name": name, "orders": len(waits),
                          "p50_wait_s": percentile(waits, 0.5),
                          "p95_wait_s": percentile(waits, 0.95)})
    one = lambda sql: db.execute(sql).fetchone()[0]  # noqa: E731
    posted = one("SELECT COUNT(*) FROM erp")
    unique = one("SELECT COUNT(*) FROM (SELECT DISTINCT customer, po FROM erp)")
    dead = one("SELECT COUNT(*) FROM jobs WHERE state='dead'")
    missing = one("SELECT COUNT(*) FROM jobs j WHERE state!='dead' AND NOT EXISTS "
                  "(SELECT 1 FROM erp e WHERE e.customer=j.customer AND e.po=j.po)")
    result = {
        "orders": total, "posted_to_erp": unique, "duplicates_in_erp": posted - unique,
        "duplicates_blocked": blocked, "lost": missing, "set_aside_for_person": dead,
        "retries": retries, "worker_crashes": crashes, "drained_in_s": now,
        "customers": customers,
    }
    db.close()
    return result
