"""Starts the database, the queue, the web, the conductor and the workers; grows the workers.

With DATABASE_URL and REDIS_URL set it uses those servers instead of starting its own.
"""

import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import time

import redis as redis_library

from . import db
from .queues import oldest_waiting, redis, worker_command

BASE_WORKERS = 2
SCALE_WHEN_OLDEST_WAITED = 1.0
STOP_AFTER_EMPTY = 1.0
PG_BIN = "/usr/lib/postgresql/15/bin"


def own_database():
    # The image holds an empty cluster; each start works on a fresh copy of it.
    shutil.rmtree("/tmp/pg", ignore_errors=True)
    shutil.copytree("/home/app/pg", "/tmp/pg", symlinks=True)
    os.chmod("/tmp/pg", 0o700)
    options = ("-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=40 "
               "-c fsync=off -c min_wal_size=2MB -c max_wal_size=16MB -c max_parallel_workers_per_gather=0 "
               "-c autovacuum_max_workers=1")
    subprocess.run([f"{PG_BIN}/pg_ctl", "-D", "/tmp/pg", "-w", "-l", "/tmp/postgres.log", "-o", options, "start"],
                   check=True, stdout=subprocess.DEVNULL)
    return "postgresql://app@/postgres?host=/tmp"


def own_redis():
    process = subprocess.Popen(["redis-server", "--port", "6379", "--bind", "127.0.0.1", "--save", "",
                                "--appendonly", "no", "--maxmemory", "48mb", "--loglevel", "warning"])
    return process, "redis://127.0.0.1:6379/0"


def main():
    children = []
    admin_url = os.environ.get("DATABASE_URL")
    own = not admin_url
    if own:
        admin_url = own_database()
    if not os.environ.get("REDIS_URL"):
        server, os.environ["REDIS_URL"] = own_redis()
        children.append(server)
    os.environ.setdefault("FAIRTURN_SECRET", secrets.token_urlsafe(32))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fairturn.settings")
    for _ in range(100):
        try:
            redis().ping()
            break
        except redis_library.ConnectionError:
            time.sleep(0.1)
    # Nothing is kept across a restart: lines, shares and cache start empty.
    redis().flushdb()
    os.environ["APP_DATABASE_URL"] = db.bootstrap(admin_url)
    port = os.environ.get("PORT", "8080")
    children.append(subprocess.Popen([
        sys.executable, "-m", "gunicorn", "fairturn.wsgi:application", "--bind", f"0.0.0.0:{port}",
        "--workers", "1", "--worker-class", "gthread", "--threads", "10", "--keep-alive", "5",
        "--log-level", "warning",
    ]))
    children.append(subprocess.Popen([sys.executable, "-m", "fairturn.conductor"]))
    children += [subprocess.Popen(worker_command(f"base{i}")) for i in range(1, BASE_WORKERS + 1)]

    stopping = []
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stopping.append(True))
    extra, empty_since = None, None
    try:
        while not stopping and all(child.poll() is None for child in children):
            time.sleep(0.1)
            extra, empty_since = scale(extra, empty_since)
    finally:
        for child in [extra, *reversed(children)]:
            if child and child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
        if own:
            subprocess.run([f"{PG_BIN}/pg_ctl", "-D", "/tmp/pg", "-m", "immediate", "stop"],
                           check=False, stdout=subprocess.DEVNULL)
    # A child that died by itself ends the container, so the host starts it again.
    return 0 if stopping else 1


def scale(extra, empty_since):
    """One more worker when the oldest job has waited too long; gone when every line is empty."""
    now, oldest = time.time(), oldest_waiting()
    if extra is None:
        if oldest and now - oldest > SCALE_WHEN_OLDEST_WAITED:
            redis().set("scale:running", 1)
            redis().rpush("scale:events", json.dumps({"what": "asked", "at": now}))
            extra = subprocess.Popen(worker_command("extra"))
        return extra, None
    if extra.poll() is not None:
        redis().rpush("scale:events", json.dumps({"what": "stopped", "at": now}))
        redis().delete("scale:running")
        return None, None
    if oldest:
        return extra, None
    empty_since = empty_since or now
    if now - empty_since > STOP_AFTER_EMPTY:
        extra.terminate()
        return extra, float("inf")
    return extra, empty_since


if __name__ == "__main__":
    sys.exit(main())
