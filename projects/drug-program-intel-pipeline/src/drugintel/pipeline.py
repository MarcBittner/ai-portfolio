"""The ETL steps: load, extract, resolve, check, publish. Each can be run again without duplicating anything."""
import os
import time
from datetime import date, timedelta

from psycopg.types.json import Jsonb

from . import checks, db, extract, resolve, sample


def reset() -> None:
    with db.connect() as c:
        c.execute(db.SCHEMA)
    run("baseline", chat=None)


def load(batch: str) -> list[int]:
    with db.connect() as c:
        for b, kind, ago, title, body in sample.DOCUMENTS:
            if b == batch:
                c.execute("""INSERT INTO documents (batch, source_type, published, title, body)
                             VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
                          (b, kind, date.today() - timedelta(days=ago), title, body))
        return [r["id"] for r in c.execute("SELECT id FROM documents WHERE batch = %s ORDER BY id", (batch,))]


def start(batch: str) -> int:
    with db.connect() as c:
        return c.execute("INSERT INTO runs (batch) VALUES (%s) RETURNING id", (batch,)).fetchone()["id"]


def step(run_id: int, name: str, detail: str, since: float) -> None:
    with db.connect() as c:
        c.execute("UPDATE runs SET steps = steps || %s WHERE id = %s",
                  (Jsonb([{"name": name, "detail": detail, "ms": int((time.monotonic() - since) * 1000)}]), run_id))


def extract_batch(run_id: int, ids: list[int], chat) -> list[dict]:
    """Records already published are reused; only new or earlier rejected ones are read again."""
    results = []
    for document_id in ids:
        with db.connect() as c:
            row = c.execute("SELECT body FROM documents WHERE id = %s", (document_id,)).fetchone()
            done = c.execute("""SELECT record, reader, note FROM extractions
                                WHERE document_id = %s AND record IS NOT NULL""", (document_id,)).fetchone()
        if done:
            results.append({"document_id": document_id, "reused": True, **done})
            continue
        state = extract.extract(row["body"], chat)
        # A model outage on one record stops further model calls for the run.
        chat = None if state.get("down") else chat
        results.append({"document_id": document_id, "reused": False, "record": state.get("record"),
                        "reader": state["reader"], "note": state.get("reason", "")})
    return results


def published(c) -> list[dict]:
    return c.execute("SELECT * FROM programs ORDER BY indication, phase DESC, name").fetchall()


def merged(c, results: list[dict]) -> tuple[list[dict], list[dict]]:
    stored = {r["document_id"]: r["record"] for r in
              c.execute("SELECT document_id, record FROM extractions WHERE record IS NOT NULL")}
    stored.update({r["document_id"]: r["record"] for r in results if r["record"]})
    dates = {r["id"]: r["published"] for r in c.execute("SELECT id, published FROM documents")}
    records = [{**rec, "document_id": i, "published": dates[i]} for i, rec in stored.items()]
    return published(c), resolve.programs(records)


def finish(run_id: int, results: list[dict], clock: float) -> str:
    """Check and publish in one transaction: a blocked run leaves the published table as it was."""
    with db.connect() as c:
        c.execute("LOCK TABLE programs IN EXCLUSIVE MODE")
        before, after = merged(c, results)
        step(run_id, "Resolve", f"{len(after)} programs after merging names and owners", clock)
        gate = checks.run_checks(results, before, after)
        ok = all(g["ok"] for g in gate if g["blocking"])
        changes = resolve.changes(before, after) if ok else []
        if ok:
            for r in results:
                c.execute("""INSERT INTO extractions (document_id, run_id, record, reader, note)
                             VALUES (%s, %s, %s, %s, %s) ON CONFLICT (document_id) DO UPDATE
                             SET run_id = excluded.run_id, record = excluded.record, reader = excluded.reader,
                                 note = excluded.note WHERE extractions.record IS NULL""",
                          (r["document_id"], run_id, Jsonb(r["record"]) if r["record"] else None, r["reader"],
                           r["note"]))
            c.execute("DELETE FROM programs")
            for p in after:
                c.execute("""INSERT INTO programs (name, aliases, sponsor, originator, target, indication, phase,
                             updated, documents) VALUES (%(name)s, %(aliases)s, %(sponsor)s, %(originator)s,
                             %(target)s, %(indication)s, %(phase)s, %(updated)s, %(documents)s)""", p)
        status = "published" if ok else "blocked"
        c.execute("UPDATE runs SET status = %s, checks = %s, changes = %s, finished = now() WHERE id = %s",
                  (status, Jsonb(gate), Jsonb(changes), run_id))
    step(run_id, "Publish", "table updated" if ok else "held back: a blocking check failed", clock)
    return status


def default_chat():
    return extract.gateway if os.environ.get("LLM_GATEWAY_URL") else None


def execute(run_id: int, batch: str, chat) -> str:
    try:
        clock = time.monotonic()
        ids = load(batch)
        step(run_id, "Load", f"{len(ids)} source records", clock)
        clock = time.monotonic()
        results = extract_batch(run_id, ids, chat)
        new = [r for r in results if not r["reused"]]
        by_model = sum(r["reader"] == "Language model" and r["record"] is not None for r in new)
        step(run_id, "Extract", f"{len(new)} read ({by_model} by the model), {len(results) - len(new)} already known, "
             f"{sum(r['record'] is None for r in results)} set aside", clock)
        return finish(run_id, results, time.monotonic())
    except Exception:
        with db.connect() as c:
            c.execute("UPDATE runs SET status = 'failed', finished = now() WHERE id = %s", (run_id,))
        raise


def run(batch: str, chat=None) -> str:
    return execute(start(batch), batch, chat)
