"""Land, check, transform, reconcile, gate, extract."""

import csv
import datetime as dt
import hashlib
import hmac
import io
import os
import time

from psycopg.types.json import Jsonb

from . import feeds, phi

TOKEN_KEY = os.environ.get("MEMBER_TOKEN_KEY", "demo-only-key").encode()


class Blocked(Exception):
    pass


def token(member_id: str) -> str:
    return "mt_" + hmac.new(TOKEN_KEY, member_id.encode(), hashlib.sha256).hexdigest()[:16]


def log_run(conn, name, stage, rows_in, rows_out, started):
    conn.execute(
        "INSERT INTO runs (file_name, stage, rows_in, rows_out, ms) VALUES (%s, %s, %s, %s, %s)",
        (name, stage, rows_in, rows_out, (time.perf_counter() - started) * 1000),
    )


def land(conn, feed: str) -> int:
    if conn.execute("SELECT 1 FROM files WHERE feed = %s", (feed,)).fetchone():
        raise Blocked("That file has already landed.")
    started = time.perf_counter()
    data = feeds.rows(feed)
    declared_rows, declared_paid = feeds.declared_totals(feed, data)
    name = feeds.FEEDS[feed]["file"]
    file_id = conn.execute(
        "INSERT INTO files (feed, name, status, declared_rows, declared_paid) "
        "VALUES (%s, %s, 'landed', %s, %s) RETURNING id",
        (feed, name, declared_rows, declared_paid),
    ).fetchone()["id"]
    with conn.cursor() as cur, cur.copy("COPY raw_rows (file_id, line, data) FROM STDIN") as copy:
        for line, row in enumerate(data, start=1):
            copy.write_row((file_id, line, Jsonb(row)))
    log_run(conn, name, "land", len(data), len(data), started)
    transform(conn, file_id)
    return file_id


def schema_problem(columns: set[str]) -> str | None:
    missing = sorted(set(feeds.CANONICAL) - columns)
    extra = sorted(columns - set(feeds.CANONICAL))
    if not missing:
        return None
    return f"Contract broken: missing {', '.join(missing)}; unexpected {', '.join(extra) or 'nothing'}."


def row_problem(row: dict) -> str | None:
    if not row["member_id"]:
        return "No member id"
    if len(row["ndc"]) != 11 or not row["ndc"].isdigit():
        return "NDC is not 11 digits"
    if not dt.date.fromisoformat(row["fill_date"]).isoformat().startswith(feeds.PERIOD):
        return "Fill date outside the period"
    return None


def transform(conn, file_id: int) -> None:
    started = time.perf_counter()
    file = conn.execute("SELECT * FROM files WHERE id = %s", (file_id,)).fetchone()
    renames = {
        m["source_column"]: m["target"]
        for m in conn.execute("SELECT * FROM mappings WHERE feed = %s", (file["feed"],))
    }
    raw = conn.execute("SELECT line, data FROM raw_rows WHERE file_id = %s ORDER BY line", (file_id,)).fetchall()
    rows = [(r["line"], {renames.get(k, k): v for k, v in r["data"].items()}) for r in raw]
    problem = schema_problem({k for _, row in rows for k in row})
    if problem:
        conn.execute("UPDATE files SET status = 'rejected', problem = %s WHERE id = %s", (problem, file_id))
        log_run(conn, file["name"], "contract check", len(rows), 0, started)
        return
    good = 0
    for line, row in rows:
        reason = row_problem(row)
        if reason:
            conn.execute(
                "INSERT INTO exceptions VALUES (%s, %s, %s, %s, %s, %s)",
                (file_id, line, row["client"], row["claim_id"], reason, row["plan_paid"]),
            )
            continue
        note, found = phi.mask(row["note"])
        conn.execute(
            "INSERT INTO claims VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (file_id, line, row["client"], row["claim_id"], row["txn"], token(row["member_id"]), row["ndc"],
             row["fill_date"], row["brand_generic"] == "G", row["plan_paid"], note, len(found)),
        )  # fmt: skip
        good += 1
    conn.execute("UPDATE files SET status = 'loaded', problem = NULL WHERE id = %s", (file_id,))
    log_run(conn, file["name"], "transform", len(rows), good, started)


def map_column(conn, feed: str, source: str, target: str) -> None:
    file = conn.execute("SELECT * FROM files WHERE feed = %s AND status = 'rejected'", (feed,)).fetchone()
    if not file:
        raise Blocked("There is no rejected file for that feed.")
    conn.execute("INSERT INTO mappings VALUES (%s, %s, %s) ON CONFLICT DO NOTHING", (feed, source, target))
    transform(conn, file["id"])


def reconciliation(conn) -> list[dict]:
    """Loaded rows plus held rows must equal what the sender's trailer claims, to the cent."""
    loaded = conn.execute("""
        SELECT f.id, f.feed, f.name, f.status, f.problem, f.declared_rows, f.declared_paid,
          coalesce(c.n, 0) + coalesce(e.n, 0) AS rows_accounted,
          coalesce(c.paid, 0) + coalesce(e.paid, 0) AS paid_accounted,
          coalesce(e.n, 0) AS held_rows, coalesce(c.phi, 0) AS phi_masked
        FROM files f
        LEFT JOIN (SELECT file_id, count(*) n, sum(plan_paid) paid, sum(phi_masked) phi
                   FROM claims GROUP BY file_id) c ON c.file_id = f.id
        LEFT JOIN (SELECT file_id, count(*) n, sum(plan_paid) paid FROM exceptions GROUP BY file_id) e
          ON e.file_id = f.id
        ORDER BY f.id""").fetchall()
    by_feed = {f["feed"]: f for f in loaded}
    out = []
    for feed, spec in feeds.FEEDS.items():
        f = by_feed.get(feed) or {"status": "missing", "name": spec["file"], "feed": feed}
        f["title"] = spec["title"]
        f["matches"] = (
            f["status"] == "loaded"
            and f["rows_accounted"] == f["declared_rows"]
            and f["paid_accounted"] == f["declared_paid"]
        )
        out.append(f)
    return out


def gate(conn, client: str, files: list[dict] | None = None) -> list[dict]:
    """Reasons this client's extract may not be published. Empty means publishable."""
    reasons = []
    for f in files or reconciliation(conn):
        if f["status"] == "missing":
            reasons.append({"reason": f"{f['title']} file has not arrived.", "owner": "Data on call"})
        elif f["status"] == "rejected":
            reasons.append({"reason": f"{f['title']} file was rejected. {f['problem']}", "owner": "Ingestion owner"})
        elif not f["matches"]:
            reasons.append({"reason": f"{f['title']} totals do not match the trailer.", "owner": "Ingestion owner"})
    held = conn.execute("SELECT count(*) n FROM exceptions WHERE client = %s", (client,)).fetchone()["n"]
    signed = conn.execute("SELECT rows FROM signoffs WHERE client = %s", (client,)).fetchone()
    if held > (signed["rows"] if signed else 0):
        reasons.append({"reason": f"{held} held rows need a sign-off.", "owner": "Client data steward"})
    return reasons


def sign_off(conn, client: str, reason: str) -> None:
    held = conn.execute("SELECT count(*) n FROM exceptions WHERE client = %s", (client,)).fetchone()["n"]
    if not held:
        raise Blocked("This client has no held rows.")
    conn.execute(
        "INSERT INTO signoffs VALUES (%s, %s, %s) ON CONFLICT (client) DO UPDATE SET rows = %s, reason = %s",
        (client, held, reason, held, reason),
    )


def publish(conn, client: str) -> dict:
    reasons = gate(conn, client)
    if reasons:
        raise Blocked(reasons[0]["reason"])
    started = time.perf_counter()
    rows = conn.execute(
        "SELECT claim_id, member_token, ndc, fill_date, generic, plan_paid FROM claim_status "
        "WHERE client = %s AND status = 'counted' ORDER BY claim_id",
        (client,),
    ).fetchall()
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    body = buffer.getvalue()
    extract = conn.execute(
        "INSERT INTO extracts (client, rows, plan_paid, sha256, body) VALUES (%s, %s, %s, %s, %s) "
        "RETURNING id, client, rows, plan_paid, sha256",
        (client, len(rows), sum(r["plan_paid"] for r in rows), hashlib.sha256(body.encode()).hexdigest(), body),
    ).fetchone()
    log_run(conn, f"extract {client}", "publish", len(rows), len(rows), started)
    return extract


def dashboard(conn) -> list[dict]:
    totals = {
        r["client"]: r
        for r in conn.execute("""
            SELECT client, count(*) claims, sum(plan_paid) plan_paid,
              round(100.0 * count(*) FILTER (WHERE generic) / count(*), 1) generic_rate
            FROM claim_status WHERE status = 'counted' GROUP BY client""")
    }
    files = reconciliation(conn)
    out = []
    for key, name in feeds.CLIENTS.items():
        row = totals.get(key) or {"claims": 0, "plan_paid": 0, "generic_rate": 0}
        out.append({**row, "client": key, "name": name, "blocked_by": gate(conn, key, files)})
    return out


def lineage(conn, client: str) -> dict:
    """Where one client's plan-paid figure comes from, and what was left out of it."""
    parts = conn.execute(
        "SELECT f.name AS file, s.status, count(*) AS rows, sum(s.plan_paid) AS plan_paid "
        "FROM claim_status s JOIN files f ON f.id = s.file_id WHERE s.client = %s "
        "GROUP BY f.name, s.status ORDER BY f.name, s.status",
        (client,),
    ).fetchall()
    held = conn.execute(
        "SELECT f.name AS file, e.line, e.claim_id, e.reason, e.plan_paid FROM exceptions e "
        "JOIN files f ON f.id = e.file_id WHERE e.client = %s ORDER BY f.id, e.line",
        (client,),
    ).fetchall()
    signoff = conn.execute("SELECT rows, reason FROM signoffs WHERE client = %s", (client,)).fetchone()
    masked = conn.execute(
        "SELECT claim_id, note FROM claims WHERE client = %s AND phi_masked > 0 ORDER BY claim_id LIMIT 5", (client,)
    ).fetchall()
    return {"parts": parts, "held": held, "signoff": signoff, "masked_notes": masked}
