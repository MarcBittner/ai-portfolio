import math
from collections import Counter
from collections.abc import Callable

import psycopg
from psycopg.types.json import Jsonb

from . import db, model, preflight

OLD, NEW = "2.7.4", "2.8.0"
ENVIRONMENTS = {"north": 1, "east": 2}
WORKER_LOCK = 2800

# Every record of a patient, in any order, folded into one number. A row count or a "last loaded" mark
# would miss a corrected value, a deleted row and a load that commits late.
FINGERPRINT = """COALESCE(bit_xor(hashtextextended(
    concat_ws('|', r.record_id, r.kind, r.value, r.taken_on - date '2000-01-01'), 0)), 0)"""


class Refused(Exception):
    def __init__(self, message: str, finding: dict | None = None):
        super().__init__(message)
        self.finding = finding


def score_table(env: str, release: str) -> str:
    return f"{env}_app.patient_score_{'_'.join(release.split('.')[:2])}"


def log(conn: psycopg.Connection, env: str, who: str, what: str) -> None:
    conn.execute(f"INSERT INTO {env}_app.upgrade_log (who, what) VALUES (%s, %s)", (who, what))


def claim(conn: psycopg.Connection, env: str) -> bool:
    """One worker per environment. The database drops the claim itself when the worker's connection dies."""
    held = conn.execute("SELECT pg_try_advisory_lock(%s, %s) AS ok", (WORKER_LOCK, ENVIRONMENTS[env])).fetchone()["ok"]
    conn.commit()
    return held


def _refuse_while_worker_runs(conn: psycopg.Connection, env: str) -> None:
    free = conn.execute("SELECT pg_try_advisory_xact_lock(%s, %s) AS ok",
                        (WORKER_LOCK, ENVIRONMENTS[env])).fetchone()["ok"]
    if not free:
        raise Refused("A worker is still building. Wait for it or stop it first.")


def upgrade_row(conn: psycopg.Connection, env: str) -> dict | None:
    return conn.execute(f"SELECT * FROM {env}_app.upgrade").fetchone()


def batches(conn: psycopg.Connection, env: str, size: int) -> int:
    last = conn.execute(f"SELECT COALESCE(max(patient_id), 0) AS n FROM {env}_data.patient").fetchone()["n"]
    return math.ceil(last / size)


def _build(conn: psycopg.Connection, env: str, release: str, which: str, args: tuple) -> list[tuple]:
    """Scores and fingerprints come from one statement, so both describe the same records."""
    patients = conn.execute(
        f"""SELECT p.patient_id, count(r.record_id) AS n, {FINGERPRINT} AS fingerprint,
                   array_agg(r.kind ORDER BY r.record_id) AS kinds, array_agg(r.value ORDER BY r.record_id) AS vals,
                   array_agg(%s::date - r.taken_on ORDER BY r.record_id) AS ages
            FROM {env}_data.patient p LEFT JOIN {env}_data.record r USING (patient_id)
            WHERE {which} GROUP BY p.patient_id ORDER BY p.patient_id""", (model.AS_OF, *args)).fetchall()
    return [(p["patient_id"],
             model.score(release, list(zip(p["kinds"], p["vals"], p["ages"], strict=True)) if p["n"] else []),
             p["n"], p["fingerprint"]) for p in patients]


def _write(conn: psycopg.Connection, env: str, release: str, rows: list[tuple]) -> None:
    if not rows:
        return
    ids, scores, counts, prints = (list(column) for column in zip(*rows, strict=True))
    conn.execute(
        f"""INSERT INTO {score_table(env, release)} (patient_id, score, records_read, fingerprint)
            SELECT * FROM unnest(%s::int[], %s::float8[], %s::int[], %s::bigint[])
            ON CONFLICT (patient_id) DO UPDATE SET score = EXCLUDED.score, records_read = EXCLUDED.records_read,
              fingerprint = EXCLUDED.fingerprint""", (ids, scores, counts, prints))


def build_all(conn: psycopg.Connection, env: str, release: str) -> None:
    _write(conn, env, release, _build(conn, env, release, "true", ()))


def prepare(conn: psycopg.Connection, env: str) -> None:
    """Preflight, then add the new table beside the old one. Safe to repeat."""
    if conn.execute(f"SELECT release FROM {env}_app.install").fetchone()["release"] == NEW:
        raise Refused(f"{NEW} is already live here.")
    failed = [c["title"] for c in preflight.check(conn, env) if not c["ok"]]
    if failed:
        raise Refused(f"Preflight failed, nothing was changed. The customer has to fix {len(failed)} "
                      f"{'thing' if len(failed) == 1 else 'things'} first.")
    if not upgrade_row(conn, env):
        conn.execute(f"CREATE TABLE {score_table(env, NEW)} (LIKE {score_table(env, OLD)} INCLUDING ALL)")
        total = conn.execute(f"SELECT count(*) AS n FROM {env}_data.patient").fetchone()["n"]
        conn.execute(f"INSERT INTO {env}_app.upgrade (batch_size) VALUES (%s)", (max(1, math.ceil(total / 60)),))
        log(conn, env, "release", f"Preflight passed. Added the {NEW} table beside the {OLD} one.")
    conn.commit()


def run_batch(conn: psycopg.Connection, env: str, half_way: Callable[[], object] = lambda: None) -> bool:
    """Builds the next batch and moves the checkpoint in the same transaction. False when none is left."""
    up = conn.execute(f"SELECT * FROM {env}_app.upgrade FOR UPDATE").fetchone()
    total = batches(conn, env, up["batch_size"])
    if up["batches_done"] >= total:
        conn.commit()
        return False
    first = up["batches_done"] * up["batch_size"]
    rows = _build(conn, env, NEW, "p.patient_id > %s AND p.patient_id <= %s", (first, first + up["batch_size"]))
    middle = len(rows) // 2
    _write(conn, env, NEW, rows[:middle])
    half_way()
    _write(conn, env, NEW, rows[middle:])
    conn.execute(f"UPDATE {env}_app.upgrade SET batches_done = batches_done + 1, completed = %s",
                 (up["batches_done"] + 1 >= total,))
    conn.commit()
    return up["batches_done"] + 1 < total


def differences(conn: psycopg.Connection, env: str, release: str) -> list[dict]:
    """Patients whose stored score was not made from the records the customer holds now."""
    return conn.execute(
        f"""WITH held AS (SELECT p.patient_id, count(r.record_id)::int AS n, {FINGERPRINT} AS fingerprint
                          FROM {env}_data.patient p LEFT JOIN {env}_data.record r USING (patient_id)
                          GROUP BY p.patient_id)
            SELECT patient_id, s.records_read AS read, held.n AS now, s.score AS score,
                   CASE WHEN s.fingerprint IS NULL THEN 'missing' WHEN held.fingerprint IS NULL THEN 'gone'
                        ELSE 'changed' END AS why
            FROM held FULL JOIN {score_table(env, release)} s USING (patient_id)
            WHERE held.fingerprint IS DISTINCT FROM s.fingerprint OR held.n IS DISTINCT FROM s.records_read
            ORDER BY patient_id""").fetchall()


def _rebuild(conn: psycopg.Connection, env: str, release: str) -> int:
    ids = [d["patient_id"] for d in differences(conn, env, release)]
    if ids:
        rows = _build(conn, env, release, "p.patient_id = ANY(%s)", (ids,))
        kept = {row[0] for row in rows}
        _write(conn, env, release, rows)
        conn.execute(f"DELETE FROM {score_table(env, release)} WHERE patient_id = ANY(%s)",
                     ([i for i in ids if i not in kept],))
    return len(ids)


def _lock_install(conn: psycopg.Connection, env: str) -> str:
    """Cut-over, roll-back and the refresh after a load take turns here. The customer's tables are never locked."""
    return conn.execute(f"SELECT release FROM {env}_app.install FOR UPDATE").fetchone()["release"]


def _finding(conn: psycopg.Connection, env: str, found: list[dict], size: int) -> dict:
    sample = [next((d for d in found if d["why"] == why), None) for why in ("missing", "gone")]
    sample = [d for d in sample if d]
    changed = [d for d in found if d["why"] == "changed"]
    now = {row[0]: row[1] for row in _build(conn, env, NEW, "p.patient_id = ANY(%s)",
                                            ([d["patient_id"] for d in changed],))}
    for d in found:
        d["would_be"] = now.get(d["patient_id"])
    changed.sort(key=lambda d: -abs(d["would_be"] - d["score"]))
    return {"total": len(found), **{w: sum(d["why"] == w for d in found) for w in ("changed", "missing", "gone")},
            "batches": Counter((d["patient_id"] - 1) // size for d in found),
            "sample": changed[:4] + sample}


def cut_over(conn: psycopg.Connection, env: str, before_switch: Callable[[], object] = lambda: None) -> None:
    release = _lock_install(conn, env)
    if release == NEW:
        raise Refused(f"{NEW} is already live here.")
    _refuse_while_worker_runs(conn, env)
    up = upgrade_row(conn, env)
    if not up:
        raise Refused("The upgrade has not started.")
    left = batches(conn, env, up["batch_size"]) - up["batches_done"]
    if left > 0:
        raise Refused(f"Not yet, batches left to build: {left}.")
    if not all(c["ok"] for c in preflight.check(conn, env)):
        raise Refused("Not yet: the customer has a preflight problem to fix first.")
    found = differences(conn, env, NEW)
    if found:
        finding = _finding(conn, env, found, up["batch_size"])
        conn.execute(f"UPDATE {env}_app.upgrade SET finding = %s", (Jsonb(finding),))
        message = (f"Cut-over refused: {len(found)} {'patient has' if len(found) == 1 else 'patients have'} "
                   f"a {NEW} score that does not match their records. Users stay on {OLD}.")
        log(conn, env, "release", message)
        conn.commit()
        raise Refused(message, finding)
    before_switch()
    _serve(conn, env, NEW)
    log(conn, env, "release", f"Every patient matches. Users now read {NEW}. The {OLD} table is kept for roll-back.")
    conn.commit()


def _serve(conn: psycopg.Connection, env: str, release: str) -> None:
    conn.execute(f"CREATE OR REPLACE VIEW {env}_app.patient_score AS SELECT patient_id, score, "
                 f"'{release}'::text AS release FROM {score_table(env, release)}")
    conn.execute(f"UPDATE {env}_app.install SET release = %s", (release,))
    conn.execute(f"UPDATE {env}_app.upgrade SET finding = NULL")


def rebuild_changed(conn: psycopg.Connection, env: str) -> int:
    _lock_install(conn, env)
    _refuse_while_worker_runs(conn, env)
    up = upgrade_row(conn, env)
    if not up or up["batches_done"] < batches(conn, env, up["batch_size"]):
        raise Refused("Finish the batches first. They read the newest records anyway.")
    n = _rebuild(conn, env, NEW)
    conn.execute(f"UPDATE {env}_app.upgrade SET finding = NULL")
    log(conn, env, "release", f"Rebuilt {n} patients for {NEW}. The other scores were left alone.")
    conn.commit()
    return n


def roll_back(conn: psycopg.Connection, env: str) -> None:
    if _lock_install(conn, env) != NEW:
        raise Refused(f"{OLD} is already what users read.")
    n = _rebuild(conn, env, OLD)
    _serve(conn, env, OLD)
    log(conn, env, "release", f"Rolled back. Users read {OLD} again, with {n} patients brought up to date first.")
    conn.commit()


def refresh_served(conn: psycopg.Connection, env: str) -> tuple[str, int]:
    """What the installed release does after each load, whichever release that is."""
    release = _lock_install(conn, env)
    n = _rebuild(conn, env, release)
    # A refusal counted before this load is out of date now.
    conn.execute(f"UPDATE {env}_app.upgrade SET finding = NULL WHERE finding IS NOT NULL")
    if release == NEW:
        conn.execute(f"UPDATE {env}_app.upgrade SET batches_done = %s",
                     (batches(conn, env, upgrade_row(conn, env)["batch_size"]),))
    conn.commit()
    return release, n


def land_load(env: str) -> None:
    """The customer's nightly load: late labs, corrected values, merged duplicates and new patients."""
    data = f"{env}_data"
    with db.connect() as conn:
        night = conn.execute(f"INSERT INTO {data}.nightly_load DEFAULT VALUES RETURNING night").fetchone()["night"]
        labs = conn.execute(f"SELECT greatest(1, count(*) / 40)::int AS n FROM {data}.patient").fetchone()["n"]
        pick = "ORDER BY md5(%s || ':' || {}) LIMIT %s"
        conn.execute(f"""INSERT INTO {data}.record (patient_id, kind, value, taken_on)
                         SELECT patient_id, 'lab', 0.9, %s FROM {data}.patient {pick.format('patient_id')}""",
                     (model.AS_OF, f"lab{night}", labs))
        fixed = conn.execute(f"""UPDATE {data}.record SET value = 1 - value WHERE record_id IN
                                 (SELECT record_id FROM {data}.record WHERE kind = 'lab' {pick.format('record_id')})""",
                             (f"fix{night}", labs // 5 + 1)).rowcount
        twins = [r["patient_id"] for r in conn.execute(
            f"SELECT patient_id FROM {data}.patient {pick.format('patient_id')}", (f"merge{night}", 8)).fetchall()]
        for duplicate, kept in zip(twins[:4], twins[4:], strict=True):
            conn.execute(f"UPDATE {data}.record SET patient_id = %s WHERE patient_id = %s", (kept, duplicate))
            conn.execute(f"DELETE FROM {data}.patient WHERE patient_id = %s", (duplicate,))
        conn.execute(f"""WITH fresh AS (INSERT INTO {data}.patient
                           SELECT max(patient_id) + g FROM {data}.patient, generate_series(1, 3) g GROUP BY g
                           RETURNING patient_id)
                         INSERT INTO {data}.record (patient_id, kind, value, taken_on)
                         SELECT patient_id, kind, 0.7, %s FROM fresh, unnest(ARRAY['encounter', 'lab', 'note']) kind""",
                     (model.AS_OF,))
    with db.product(env) as conn:
        release, n = refresh_served(conn, env)
        log(conn, env, "customer", f"Nightly load landed: {labs} late labs, {fixed} corrected values, 4 merged "
                                   f"duplicates, 3 new patients. {release} refreshed {n} patients.")
