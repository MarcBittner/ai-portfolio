"""The same twelve messages in 200 shuffled deliveries, our way and by message id alone.

python -m orderpost.count            first 200 seeds, writes count_result.json
python -m orderpost.count held-out   200 other seeds, writes count_held_out.json
"""

import json
import random
import sys
import tempfile
from pathlib import Path

from . import db, engine, night, secondbook, usual

SEEDS = {"first": range(200), "held-out": range(5000, 5200)}
FILES = {"first": "count_result.json", "held-out": "count_held_out.json"}
FACTOR = 12


def shuffled(seed):
    """Twelve messages in a random order, with one to four extra copies, half of them under a new message id."""
    rng = random.Random(seed)
    out = night.deliveries()
    copies = rng.randint(1, 4)
    new_ids = copies // 2 if seed % 2 == 0 else (copies + 1) // 2
    for n in range(copies):
        copy = dict(rng.choice(out[:12]))
        if n < new_ids:
            copy["message_id"] += f"-again{n}"
        out.append(copy)
    rng.shuffle(out)
    for i, d in enumerate(out):
        d["received_at"] = engine.later("2027-01-03T20:00:00Z", 10 * i)
    return out, rng


def ledger(conn):
    rows = conn.execute(
        "SELECT e.location, e.order_id, l.account, sum(l.debit_cents - l.credit_cents) AS cents,"
        " coalesce(sum(l.units), 0) AS units FROM journal_entry e JOIN journal_line l ON l.entry_id = e.id"
        " GROUP BY 1, 2, 3").fetchall()
    orders = {}
    for r in rows:
        figures = orders.setdefault((r["location"], r["order_id"]), [0] * 6)
        figures[("1100", "4000", "2200", "5000", "1300").index(r["account"])] += r["cents"]
        figures[5] += r["units"]
    return {k: tuple(v) for k, v in orders.items() if any(v)}


def run(seed, way, folder):
    """One night. Every tenth run the program stops in the middle of a message and is started again."""
    deliveries, rng = shuffled(seed)
    approve_before = rng.randint(0, len(deliveries))
    stop_at = rng.randrange(len(deliveries)) if seed % 10 == 0 else None
    stop_write = rng.randrange(2)
    path = str(Path(folder) / f"{way}-{seed}.db") if stop_at is not None else ":memory:"
    conn = db.connect(path)
    stops = 0
    armed = None

    def act(step):
        nonlocal conn, stops
        try:
            step()
            return True
        except db.Stop:
            conn.close()
            conn = db.open_existing(path)
            stops += 1
            if way == "ours":
                engine.resume(conn)
            else:
                usual.Usual(conn).resume()
            return False

    def approve():
        if way == "ours":
            engine.approve_rule(conn, FACTOR, night.PROPOSER, night.APPROVER, "2027-01-04T08:00:00Z")
        else:
            usual.Usual(conn).approve_rule(FACTOR, "2027-01-04T08:00:00Z")

    def deliver(d):
        if way == "ours":
            engine.deliver(conn, d)
        else:
            usual.Usual(conn).deliver(d)

    for i, d in enumerate(deliveries):
        if i == approve_before:
            approve()
        if i == stop_at:
            armed = stop_write
        if armed is not None:
            conn.stop_after = armed
            if not act(lambda d=d: deliver(d)):
                armed = None
                deliver(d)  # not acknowledged before the stop, so it is delivered again
        else:
            deliver(d)
    if approve_before == len(deliveries):
        approve()
    result = ledger(conn)
    conn.close()
    return result, stops


def count(which="first"):
    wanted = secondbook.expected([d["body"] for d in night.deliveries()], FACTOR)
    out = {"deliveries": len(SEEDS[which]), "ours": 0, "usual": 0, "stops": 0}
    with tempfile.TemporaryDirectory() as folder:
        for seed in SEEDS[which]:
            ours, stops = run(seed, "ours", folder)
            out["ours"] += ours == wanted
            out["stops"] += stops
            out["usual"] += run(seed, "usual", folder)[0] == wanted
    return out


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "first"
    result = count(which)
    (db.DATA / FILES[which]).write_text(json.dumps(result) + "\n")
    print(result)
