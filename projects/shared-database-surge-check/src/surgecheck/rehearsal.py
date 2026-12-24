"""Plays the peak hour on a throwaway PostgreSQL, with PgBouncer in front where the files say so.

One connection here stands for `scale` real ones. Workers behave like PHP: connect, run queries, build the page,
disconnect. Nothing about the outcome is computed; it is counted from what the servers answered."""

from __future__ import annotations

import asyncio
import contextlib
import math
import os
import re
import shutil
import signal
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Self

import psycopg

from .budget import Result

MOST_CONNECTIONS = 48
SHOWN_NEIGHBOURS = 7
CALM_SECONDS = 0.8
RAMP_SECONDS = 3.0
PEAK_SECONDS = 2.6
CRON_RUNNERS = 2
TASKS = 10
TASK_SECONDS = 0.12
RESERVED = 3
STARTUP_OPTIONS = "--client_encoding=utf8 --standard_conforming_strings=on"


@dataclass
class Neighbour:
    name: str
    workers: int
    pooled: bool


@dataclass
class Plan:
    scale: int
    usable: int
    total: int
    neighbours: list[Neighbour]
    neighbour_pool: int
    site_workers: int
    site_pooled: bool
    site_pool: int
    pool_mode: str
    pods: int
    cron_pooled: bool
    page_s: float
    database_s: float
    session_lock: bool
    cursors: bool
    sends_options: bool


def apportion(sizes: list[int], total: int) -> list[int]:
    """Largest remainder, with at least one for everybody who has any."""
    whole = sum(sizes) or 1
    exact = [s * total / whole for s in sizes]
    out = [max(1, math.floor(x)) if s else 0 for x, s in zip(exact, sizes, strict=True)]
    order = sorted(range(len(sizes)), key=lambda i: exact[i] - math.floor(exact[i]), reverse=True)
    while sum(out) < total and any(sizes):
        for i in order:
            if sum(out) < total and sizes[i]:
                out[i] += 1
    while sum(out) > total and max(out, default=0) > 1:
        out[out.index(max(out))] -= 1
    return out


def plan(r: Result, page_ms: float = 600, database_ms: float = 180) -> Plan:
    rows = sorted(r.neighbours, key=lambda n: n.connections, reverse=True)
    groups = [(n.site, n.connections, n.pooled) for n in rows[:SHOWN_NEIGHBOURS]]
    if len(rows) > SHOWN_NEIGHBOURS:
        rest = rows[SHOWN_NEIGHBOURS:]
        groups.append((f"{len(rest)} more sites", sum(n.connections for n in rest), False))
    scale = max(1, math.ceil(max(r.total, r.usable) / MOST_CONNECTIONS))
    usable = max(1, round(r.usable / scale))
    total = max(1, round(r.total / scale))
    if r.total > r.usable:
        total = max(total, usable + 1)
    else:
        usable = max(total, usable)

    parts = apportion([r.site_ceiling] + [g[1] for g in groups], total)
    total = sum(parts)
    if r.total <= r.usable:
        usable = max(total, usable)
    web_pooled = r.pool is not None and (not r.cron_pooled or r.site_clients > r.site.cron)
    clients = max(1, round(r.site_clients / scale)) if web_pooled else parts[0]
    lock = r.config.lock_factory
    return Plan(
        scale, usable, total, [Neighbour(g[0], p, g[2]) for g, p in zip(groups, parts[1:], strict=True) if p],
        sum(p for g, p in zip(groups, parts[1:], strict=True) if g[2]), clients, web_pooled, parts[0],
        r.pool.mode if r.pool else "transaction", r.pods_at_peak, r.cron_pooled, page_ms / 1000, database_ms / 1000,
        lock is None or "postgres_lock" in lock or "auto" in lock, r.config.fetch_buffer > 0,
        not r.config.options_in_database and r.pool is not None,
    )  # fmt: skip


def program(name: str) -> str | None:
    if os.environ.get("PG_BIN"):
        path = Path(os.environ["PG_BIN"]) / name
        if path.exists():
            return str(path)
    found = shutil.which(name)
    if found:
        return found
    return next((str(p) for p in sorted(Path("/usr/lib/postgresql").glob(f"*/bin/{name}"), reverse=True)), None)


def available() -> bool:
    return all(program(p) for p in ("postgres", "initdb", "pgbouncer")) and os.geteuid() != 0


class Lab:
    """One PostgreSQL and one PgBouncer in a folder that is deleted afterwards."""

    def __init__(self, p: Plan):
        self.p = p
        self.dir = Path(tempfile.mkdtemp(prefix="lab-"))
        self.children: list[asyncio.subprocess.Process] = []
        self.logs = {name: (self.dir / f"{name}.log").open("wb") for name in ("postgres", "pgbouncer")}

    async def __aenter__(self) -> Self:
        try:
            await self.start()
        except BaseException:
            await self.__aexit__()
            raise
        return self

    async def start(self) -> None:
        data = self.dir / "data"
        template = os.environ.get("PG_TEMPLATE")
        if template:
            await asyncio.to_thread(shutil.copytree, template, data)
            data.chmod(0o700)
        else:
            initdb = await asyncio.create_subprocess_exec(
                program("initdb"), "-D", str(data), "-U", "platform", "--auth=trust", "--no-sync", "--wal-segsize=1",
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            )  # fmt: skip
            await initdb.wait()
        settings = {
            "unix_socket_directories": self.dir, "listen_addresses": "", "shared_buffers": "16MB", "fsync": "off",
            "max_connections": self.p.usable + CRON_RUNNERS + RESERVED, "superuser_reserved_connections": RESERVED,
            "max_wal_senders": 0, "max_worker_processes": 0, "max_parallel_workers": 0, "autovacuum": "off",
            "jit": "off", "min_wal_size": "2MB", "max_wal_size": "16MB", "log_line_prefix": "",
        }  # fmt: skip
        args = [x for k, v in settings.items() for x in ("-c", f"{k}={v}")]
        await self.spawn("postgres", "-D", str(data), *args)
        admin = await self.wait_for(self.dsn(user="platform"))
        async with admin:
            await admin.execute("CREATE ROLE site LOGIN")
            for sql in (
                "CREATE TABLE learner AS SELECT g AS id FROM generate_series(1, 40) g",
                f"CREATE TABLE task AS SELECT g AS id, 0 AS runs, false AS done FROM generate_series(1, {TASKS}) g",
                "CREATE TABLE task_lock (task int PRIMARY KEY, owner int NOT NULL)",
                "GRANT ALL ON ALL TABLES IN SCHEMA public TO site",
            ):
                await admin.execute(sql)
        await self.start_pooler()

    async def spawn(self, name: str, *args: str) -> None:
        log = self.logs[name]
        self.children.append(await asyncio.create_subprocess_exec(program(name), *args, stdout=log, stderr=log))

    async def start_pooler(self) -> None:
        # The site and its pooled neighbours are separate databases in pgbouncer.ini, so each has its own pool.
        ini = (
            f"[databases]\nrequested = host={self.dir} dbname=postgres user=site pool_size={max(1, self.p.site_pool)}\n"
            f"neighbour = host={self.dir} dbname=postgres user=site pool_size={max(1, self.p.neighbour_pool)}\n"
            f"[pgbouncer]\nlisten_addr =\nlisten_port = 6432\nunix_socket_dir = {self.dir}\nauth_type = any\n"
            f"pool_mode = {self.p.pool_mode}\nmax_client_conn = 300\nlog_connections = 0\nlog_disconnections = 0\n"
        )
        (self.dir / "pgbouncer.ini").write_text(ini)
        await self.spawn("pgbouncer", str(self.dir / "pgbouncer.ini"))
        end = time.monotonic() + 5
        while not (self.dir / ".s.PGSQL.6432").exists():
            if time.monotonic() > end:
                raise RuntimeError("PgBouncer did not start")
            await asyncio.sleep(0.02)

    def dsn(self, database: str = "postgres", user: str = "site") -> dict:
        port = 5432 if database == "postgres" else 6432
        return {"host": str(self.dir), "port": port, "dbname": database, "user": user, "connect_timeout": 10}

    async def wait_for(self, dsn: dict) -> psycopg.AsyncConnection:
        end = time.monotonic() + 15
        while True:
            try:
                return await connect(dsn)
            except psycopg.Error:
                if time.monotonic() > end or self.children[0].returncode is not None:
                    raise
                await asyncio.sleep(0.05)

    async def __aexit__(self, *_) -> None:
        for child in reversed(self.children):
            with contextlib.suppress(ProcessLookupError):
                child.send_signal(signal.SIGQUIT)
        for child in self.children:
            try:
                await asyncio.wait_for(child.wait(), 5)
            except TimeoutError:
                child.kill()
        for log in self.logs.values():
            log.close()
        await asyncio.to_thread(shutil.rmtree, self.dir, True)


async def connect(dsn: dict) -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(**dsn, autocommit=True, prepare_threshold=None)


@dataclass
class Tally:
    served: Counter
    refused: Counter
    buckets: list[dict]
    began: float

    def note(self, who: str, ok: bool) -> None:
        if time.monotonic() > self.began + len(self.buckets) * 0.4:
            return
        (self.served if ok else self.refused)[who] += 1
        if who != "site":
            slot = min(len(self.buckets) - 1, int((time.monotonic() - self.began) / 0.4))
            self.buckets[slot]["served" if ok else "refused"] += 1


async def php_worker(who: str, dsn: dict, p: Plan, start: float, end: float, tally: Tally, number: int) -> None:
    """Pages back to back: at a deadline a worker is never idle."""
    await asyncio.sleep(max(0, tally.began + start - time.monotonic()) + (number * 0.037) % p.page_s)
    while time.monotonic() < end:
        try:
            conn = await connect(dsn)
            async with conn:
                await conn.execute("SELECT count(*) FROM learner")
                await conn.execute("SELECT pg_sleep(%s)", (p.database_s,))
                await asyncio.sleep(p.page_s - p.database_s)
            tally.note(who, True)
            await asyncio.sleep(0.02)
        except psycopg.Error:
            tally.note(who, False)
            await asyncio.sleep(0.15)


async def cron_runner(number: int, dsn: dict, p: Plan, end: float, failed: Counter) -> None:
    """Asks for each task's lock, checks that the task is still due, runs it, then gives the lock back."""
    await asyncio.sleep(number * 0.03)
    conn = None
    while conn is None:
        try:
            conn = await connect(dsn)
        except psycopg.Error:
            if time.monotonic() > end:
                return
            await asyncio.sleep(0.1)
    async with conn:
        while time.monotonic() < end:
            due = await (await conn.execute("SELECT id FROM task WHERE NOT done ORDER BY id")).fetchall()
            if not due:
                return
            for (task,) in due:
                if time.monotonic() > end:
                    return
                if not await take(conn, p, task, number):
                    continue
                still = await (await conn.execute("SELECT NOT done FROM task WHERE id = %s", (task,))).fetchone()
                if still[0]:
                    await run_task(conn, p, task, failed)
                await give_back(conn, p, task, number)
            await asyncio.sleep(0.05)


async def take(conn, p: Plan, task: int, number: int) -> bool:
    if p.session_lock:
        return (await (await conn.execute("SELECT pg_try_advisory_lock(%s)", (task,))).fetchone())[0]
    got = await conn.execute("INSERT INTO task_lock VALUES (%s, %s) ON CONFLICT DO NOTHING", (task, number))
    return got.rowcount == 1


async def give_back(conn, p: Plan, task: int, number: int) -> None:
    if p.session_lock:
        await conn.execute("SELECT pg_advisory_unlock(%s)", (task,))
    else:
        await conn.execute("DELETE FROM task_lock WHERE task = %s AND owner = %s", (task, number))


async def run_task(conn, p: Plan, task: int, failed: Counter) -> None:
    await asyncio.sleep(TASK_SECONDS)
    await conn.execute("UPDATE task SET runs = runs + 1 WHERE id = %s", (task,))
    if p.cursors:
        name = f"export_{task}"
        try:
            await conn.execute(f"DECLARE {name} NO SCROLL CURSOR WITH HOLD FOR SELECT id FROM learner")
            for _ in range(4):
                await conn.execute(f"FETCH 10 FROM {name}")
                await asyncio.sleep(0.02)
            await conn.execute(f"CLOSE {name}")
        except psycopg.Error as exc:
            failed[str(exc).split("\n")[0]] += 1
    await conn.execute("UPDATE task SET done = true WHERE id = %s", (task,))


async def watch_connections(admin, end: float, began: float, samples: list) -> None:
    while time.monotonic() < end:
        row = await (await admin.execute("SELECT count(*) FROM pg_stat_activity WHERE usename = 'site'")).fetchone()
        samples.append([round(time.monotonic() - began, 2), row[0]])
        await asyncio.sleep(0.1)


async def run(r: Result, page_ms: float = 600, database_ms: float = 180) -> dict:
    p = plan(r, min(max(page_ms, 100), 1500), min(max(database_ms, 20), 1500))
    p.database_s = min(p.database_s, p.page_s)
    async with Lab(p) as lab:
        admin = await connect(lab.dsn(user="platform"))
        async with admin:
            length = CALM_SECONDS + RAMP_SECONDS + PEAK_SECONDS
            began = time.monotonic()
            end = began + length
            tally = Tally(Counter(), Counter(), [], began)
            tally.buckets += [{"served": 0, "refused": 0} for _ in range(math.ceil(length / 0.4))]
            samples: list = []
            site_dsn = lab.dsn("requested" if p.site_pooled else "postgres")
            cron_dsn = lab.dsn("requested" if p.cron_pooled else "postgres")
            if p.sends_options:
                if p.site_pooled:
                    site_dsn["options"] = STARTUP_OPTIONS
                if p.cron_pooled:
                    cron_dsn["options"] = STARTUP_OPTIONS
            jobs, number = [watch_connections(admin, end, began, samples)], 0
            for n in p.neighbours:
                dsn = lab.dsn("neighbour" if n.pooled else "postgres")
                for _ in range(n.workers):
                    number += 1
                    jobs.append(php_worker(n.name, dsn, p, 0, end, tally, number))
            for i in range(p.site_workers):
                start = CALM_SECONDS + RAMP_SECONDS * i / p.site_workers
                jobs.append(php_worker("site", site_dsn, p, start, end, tally, 0))
            failed: Counter = Counter()
            if r.site.cron:
                peak = CALM_SECONDS + RAMP_SECONDS * 0.4

                async def cron(number: int) -> None:
                    await asyncio.sleep(peak)
                    await cron_runner(number, cron_dsn, p, end, failed)

                jobs += [cron(n) for n in range(CRON_RUNNERS)]
            await asyncio.gather(*jobs)

            tasks = [n for (n,) in await (await admin.execute("SELECT runs FROM task")).fetchall()]
            left = await (
                await admin.execute(
                    "SELECT (SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND granted)"
                    " + (SELECT count(*) FROM task_lock)"
                )
            ).fetchone()
        log = []
        for name in ("postgres.log", "pgbouncer.log"):
            for line in (lab.dir / name).read_text(errors="replace").splitlines():
                if re.search(r"FATAL|unsupported startup|cursor .* does not exist|you don't own a lock", line):
                    if "database system is" in line:
                        continue
                    line = re.sub(r"^.*?(FATAL|ERROR|WARNING):\s*", r"\1: ", line).replace(str(lab.dir), "")
                    log.append(f"{name}: " + re.sub(r"export_\d+", "export_N", line))
    counted = Counter(log)
    names = [n.name for n in p.neighbours]
    cron = None
    if r.site.cron:
        cron = {
            "due": TASKS, "once": tasks.count(1), "twice": sum(n > 1 for n in tasks), "never": tasks.count(0),
            "locks_left": left[0], "exports_failed": sum(failed.values()),
        }  # fmt: skip
    out = {
        "scale": p.scale, "limit": p.usable + CRON_RUNNERS, "needed": p.total + CRON_RUNNERS, "seconds": round(length, 1),
        "ramp": [CALM_SECONDS, CALM_SECONDS + RAMP_SECONDS], "pods": p.pods,
        "neighbours": {"served": sum(tally.served[n] for n in names), "refused": sum(tally.refused[n] for n in names)},
        "by_site": [{"site": n, "served": tally.served[n], "refused": tally.refused[n]} for n in names],
        "site": {"served": tally.served["site"], "refused": tally.refused["site"]},
        "cron": cron, "buckets": tally.buckets, "samples": samples,
        "log": [line for line, _ in counted.most_common(4)],
        "log_counts": [n for _, n in counted.most_common(4)],
    }  # fmt: skip
    out["agrees"], out["summary"] = compare(r, out)
    return out


def compare(r: Result, out: dict) -> tuple[bool, str]:
    """Says plainly when the rehearsal did not show what the check predicted."""
    blocks = {f.code for f in r.findings if f.blocks}
    cron = out["cron"] or {}
    seen = {
        "neighbours": out["neighbours"]["refused"] + (0 if r.neighbours else out["site"]["refused"]),
        "task_lock": cron.get("twice", 0) + cron.get("locks_left", 0),
        "cursors": cron.get("exports_failed", 0),
    }
    expected = {c for c in seen if c in blocks}
    missing = [c for c in expected if not seen[c]]
    surprise = [c for c in seen if c not in expected and seen[c]]
    words = {
        "neighbours": "neighbours being refused", "task_lock": "a broken task lock", "cursors": "a failed export",
    }  # fmt: skip
    if missing:
        return False, f"The check predicts {' and '.join(words[c] for c in missing)}. This run did not hit it."
    if surprise:
        return False, f"This run showed {' and '.join(words[c] for c in surprise)}, which the check did not predict."
    if expected:
        return True, f"The run showed what the check predicts: {' and '.join(words[c] for c in seen if c in expected)}."
    return True, "The run agrees with the check: no neighbour was refused, and no lock or export failed."
