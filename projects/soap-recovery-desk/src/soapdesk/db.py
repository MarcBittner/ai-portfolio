"""The legacy service database on PostgreSQL, its backups and the restore test."""

import glob
import os
import shutil
import subprocess
import tempfile
import time
from datetime import UTC, date, datetime
from pathlib import Path

import psycopg
from psycopg import sql

TABLES = ("member", "eligibility", "message_log")
SCRATCH = "restore_check"


def url():
    return os.environ["DATABASE_URL"]


def connect(dbname=None):
    kwargs = {"dbname": dbname} if dbname else {}
    return psycopg.connect(url(), autocommit=True, **kwargs)


def tool(name):
    found = shutil.which(name, path=os.environ.get("PG_BIN")) if os.environ.get("PG_BIN") else None
    versioned = sorted(glob.glob(f"/usr/lib/postgresql/*/bin/{name}"))
    return found or (versioned[-1] if versioned else name)


def dsn_for(dbname):
    return psycopg.conninfo.make_conninfo(url(), dbname=dbname)


def members():
    last = ["Alvarez", "Brooks", "Chen", "Dubois", "Ellis", "Farah", "Grant", "Haddad", "Ito", "Jensen"]
    first = ["Ana", "Ben", "Cora", "Dev", "Eli", "Fay"]
    for i in range(600):
        yield (f"{i * 37 + 1000:010d}", f"{last[i % 10]}, {first[i % 6]}",
               date(1950 + i % 55, 1 + i % 12, 1 + i % 28), "active" if i % 9 else "ended")


def seed():
    with connect() as c:
        c.execute("drop table if exists message_log, eligibility, member")
        c.execute("create table member (member_id text primary key, name text not null, born date not null)")
        c.execute("create table eligibility (member_id text primary key references member, status text not null)")
        c.execute("create table message_log (id serial primary key, at timestamptz not null default now(),"
                  " service text not null, outcome text not null)")
        with c.cursor() as cur:
            rows = list(members())
            cur.executemany("insert into member values (%s,%s,%s)", [r[:3] for r in rows])
            cur.executemany("insert into eligibility values (%s,%s)", [(r[0], r[3]) for r in rows])
            cur.executemany("insert into message_log (service, outcome) values (%s,%s)",
                            [("eligibility", "ok") for _ in range(1500)])


def lookup(member_id, dbname=None):
    with connect(dbname) as c:
        return c.execute("select m.member_id, m.name, m.born, e.status from member m"
                         " join eligibility e using (member_id) where m.member_id = %s", (member_id,)).fetchone()


def log(service, outcome):
    with connect() as c:
        c.execute("insert into message_log (service, outcome) values (%s,%s)", (service, outcome))


def manifest(dbname=None):
    out = {}
    with connect(dbname) as c:
        for t in TABLES:
            exists = c.execute("select to_regclass(%s)", ("public." + t,)).fetchone()[0]
            if not exists:
                out[t] = {"rows": 0, "checksum": "missing"}
                continue
            rows, checksum = c.execute(sql.SQL(
                "select count(*), coalesce(md5(string_agg(x::text, '|' order by x::text)), '') from {} x"
            ).format(sql.Identifier(t))).fetchone()
            out[t] = {"rows": rows, "checksum": checksum[:12]}
    return out


class Backups:
    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="backups-"))
        self.last = None

    def take(self, skip_message_log=False):
        path = self.dir / "exchange.dump"
        args = [tool("pg_dump"), "-Fc", "-f", str(path), "-d", url()]
        if skip_message_log:
            args.append("--exclude-table-data=public.message_log")
        before = manifest()
        done = subprocess.run(args, check=False, capture_output=True, text=True, timeout=120)
        self.last = {"path": path, "at": datetime.now(UTC), "exit": done.returncode, "manifest": before,
                     "bytes": path.stat().st_size if path.exists() else 0,
                     "command": "pg_dump -Fc" + (" --exclude-table-data=public.message_log" if skip_message_log else "")}
        return self.last

    def damage(self):
        data = self.last["path"].read_bytes()
        self.last["path"].write_bytes(data[: len(data) * 2 // 3])

    def restore_test(self, sample_member):
        """Restore into an empty database, compare every table and ask the service's own question of the copy."""
        started = time.monotonic()
        with connect() as c:
            c.execute(sql.SQL("drop database if exists {} with (force)").format(sql.Identifier(SCRATCH)))
            c.execute(sql.SQL("create database {} template template0").format(sql.Identifier(SCRATCH)))
        steps = []
        try:
            done = subprocess.run([tool("pg_restore"), "--exit-on-error", "--no-owner", "-d", dsn_for(SCRATCH),
                                   str(self.last["path"])], check=False, capture_output=True, text=True, timeout=120)
            error = done.stderr.strip().splitlines()[-1] if done.returncode else ""
            steps.append({"step": "pg_restore into an empty database", "ok": done.returncode == 0,
                          "detail": error.replace(str(self.last["path"]), "exchange.dump")[:200] or "exit 0"})
            tables = []
            if done.returncode == 0:
                restored = manifest(SCRATCH)
                for t in TABLES:
                    want, got = self.last["manifest"][t], restored[t]
                    tables.append({"table": t, "expected": want["rows"], "restored": got["rows"],
                                   "ok": want == got})
                bad = [t["table"] for t in tables if not t["ok"]]
                steps.append({"step": "Row counts and checksums match the backup manifest", "ok": not bad,
                              "detail": "all tables match" if not bad else "differs: " + ", ".join(bad)})
                row = lookup(sample_member, SCRATCH)
                steps.append({"step": "Eligibility query answers from the restored copy",
                              "ok": row is not None and row == lookup(sample_member),
                              "detail": f"member {sample_member}: {row[3] if row else 'not found'}"})
        finally:
            with connect() as c:
                c.execute(sql.SQL("drop database if exists {} with (force)").format(sql.Identifier(SCRATCH)))
        return {"ok": all(s["ok"] for s in steps), "steps": steps, "tables": tables,
                "seconds": round(time.monotonic() - started, 1),
                "backup_age_seconds": int((datetime.now(UTC) - self.last["at"]).total_seconds())}


