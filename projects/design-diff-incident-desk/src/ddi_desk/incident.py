"""Stage 3: production incident. Reads a log timeline, finds when it went wrong and what changed just before."""
import re
from collections import Counter

LINE = re.compile(r"^(\d\d:\d\d:\d\d)\s+(\w+)\s+(\S+)\s+(.*)$")

CAUSES = [
    ("retry-storm", re.compile(r"retry attempt [3-9]"), "Retries multiplied load on a dependency that was already slow.",
     ["Add jittered backoff and a retry budget", "Set a 3 s call timeout", "Alert on retries per request above 1.5"]),
    ("pool-exhausted", re.compile(r"connection pool exhausted|timeout waiting for connection"),
     "Database connections ran out, so every request queued behind a few slow queries.",
     ["Index the slow query", "Cap query time at 2 s", "Alert on pool wait above 100 ms"]),
    ("bad-config", re.compile(r"config .* invalid|missing env"), "A deploy shipped configuration the service rejects.",
     ["Validate config in CI", "Roll out to 5% of hosts first", "Roll back, then fix forward"]),
]

SAMPLES = {
    "storm": {
        "label": "Checkout latency spike",
        "log": """10:00:01 INFO  api     GET /quote 200 120ms
10:02:10 INFO  deploy  release 2026.12.18 rolled out
10:03:02 WARN  vendor  quote vendor B latency 4800ms
10:03:04 WARN  api     retry attempt 3 for quote q-181
10:03:05 WARN  api     retry attempt 4 for quote q-182
10:03:05 ERROR api     GET /quote 504 30000ms
10:03:09 WARN  api     retry attempt 5 for quote q-183
10:03:12 ERROR api     GET /quote 504 30000ms
10:03:20 ERROR api     GET /quote 504 30000ms
10:04:00 ERROR api     GET /quote 504 30000ms""",
    },
    "pool": {
        "label": "Ledger writes stall",
        "log": """14:00:05 INFO  api     POST /ledger 201 80ms
14:10:00 INFO  deploy  release 2026.12.19 rolled out
14:11:30 WARN  db      slow query 6100ms: SELECT sum(amount) FROM ledger WHERE customer_id=?
14:12:01 ERROR api     connection pool exhausted (20/20)
14:12:03 ERROR api     POST /ledger 500 timeout waiting for connection
14:12:09 ERROR api     POST /ledger 500 timeout waiting for connection
14:12:30 ERROR api     POST /ledger 500 timeout waiting for connection""",
    },
    "config": {
        "label": "Service will not start",
        "log": """09:00:00 INFO  api     GET /health 200 2ms
09:20:11 INFO  deploy  release 2026.12.20 rolled out
09:20:14 ERROR api     config RATE_LIMIT invalid: 'ten'
09:20:15 ERROR api     GET /health 503 1ms
09:20:30 ERROR api     GET /health 503 1ms""",
    },
}


def analyse(log: str) -> dict:
    rows = []
    for raw in log.splitlines():
        m = LINE.match(raw.strip())
        if m:
            rows.append({"t": m[1], "level": m[2], "src": m[3], "msg": m[4]})
    if not rows:
        return {"error": "no parsable lines (expected: HH:MM:SS LEVEL source message)"}
    levels = Counter(r["level"] for r in rows)
    first_bad = next((r for r in rows if r["level"] in ("WARN", "ERROR")), None)
    deploys = [r for r in rows if r["src"] == "deploy"]
    before = [d for d in deploys if first_bad and d["t"] <= first_bad["t"]]
    text = "\n".join(r["msg"] for r in rows)
    cause = next((c for c in CAUSES if c[1].search(text)), None)
    out = {"lines": len(rows), "levels": dict(levels), "first_bad": first_bad,
           "suspect_change": before[-1] if before else None}
    if cause:
        out.update(cause_id=cause[0], root_cause=cause[2], actions=cause[3], confidence="pattern match")
    else:
        out.update(cause_id=None, root_cause="No known pattern; start from the first warning and the last change.",
                   actions=["Reproduce with the first warning's inputs"], confidence="none")
    return out
