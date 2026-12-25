import subprocess
import sys
import time

from . import db, engine

_workers: dict[str, subprocess.Popen] = {}

HOLDERS = """SELECT pid FROM pg_locks WHERE locktype = 'advisory' AND classid = %s AND objid = %s AND granted
             AND database = (SELECT oid FROM pg_database WHERE datname = current_database())"""


def command(env: str) -> list[str]:
    return [sys.executable, "-m", "upgrader.worker", env]


def holders(conn, env: str) -> list[int]:
    return [r["pid"] for r in conn.execute(HOLDERS, (engine.WORKER_LOCK, engine.ENVIRONMENTS[env])).fetchall()]


def run(env: str) -> None:
    with db.product(env) as conn:
        if holders(conn, env):
            raise engine.Refused("A worker is already on this environment.")
        engine.prepare(conn, env)
        up = engine.upgrade_row(conn, env)
        if up["batches_done"] >= engine.batches(conn, env, up["batch_size"]):
            raise engine.Refused("Every batch is already built. Cut over next.")
        conn.execute(f"UPDATE {env}_app.upgrade SET finding = NULL, error = NULL")
    worker = _workers[env] = subprocess.Popen(command(env))
    with db.connect() as conn:
        conn.autocommit = True
        for _ in range(200):
            if worker.poll() is not None or holders(conn, env):
                return
            time.sleep(0.05)
    raise engine.Refused("The worker did not start.")


def stop(env: str) -> bool:
    """SIGKILL, so the worker gets no chance to tidy up. True when there was one to kill."""
    worker = _workers.pop(env, None)
    with db.connect() as conn:
        conn.autocommit = True
        was_running = bool(holders(conn, env))
        if worker:
            worker.kill()
            worker.wait()
        for _ in range(100):
            left = holders(conn, env)
            if not left:
                return was_running
            if not worker:
                conn.execute("SELECT pg_terminate_backend(pid) FROM unnest(%s::int[]) pid", (left,))
            time.sleep(0.05)
    raise engine.Refused("The worker's connection is still open.")


def stop_all() -> None:
    for env in engine.ENVIRONMENTS:
        stop(env)
