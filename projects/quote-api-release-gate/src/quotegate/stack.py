"""A private Postgres and PostgREST pair under /tmp, started with the app."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent


def jwt(secret: str, claims: dict) -> str:
    def b64(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    head = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = b64(json.dumps(claims).encode())
    sig = hmac.new(secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{b64(sig)}"


FINGERPRINT = """
SELECT string_agg(line, E'\\n' ORDER BY line) FROM (
  SELECT concat_ws(' ', 'col', table_name, column_name, data_type) AS line
    FROM information_schema.columns WHERE table_schema = 'public'
  UNION ALL SELECT concat_ws(' ', 'view', viewname, definition)
    FROM pg_views WHERE schemaname = 'public'
  UNION ALL SELECT concat_ws(' ', 'idx', indexname, indexdef)
    FROM pg_indexes WHERE schemaname = 'public'
  UNION ALL SELECT concat_ws(' ', 'pol', tablename, policyname, roles::text, qual)
    FROM pg_policies WHERE schemaname = 'public'
  UNION ALL SELECT concat_ws(' ', 'rel', relname, relkind::text, relacl::text,
                             reloptions::text, relrowsecurity::text)
    FROM pg_class WHERE relnamespace = 'public'::regnamespace
  UNION ALL SELECT concat_ws(' ', 'fn', proname, prosrc)
    FROM pg_proc WHERE pronamespace = 'public'::regnamespace
) t
"""


class Stack:
    def __init__(self) -> None:
        self.bin = Path(os.environ.get("PG_BIN", "/usr/lib/postgresql/17/bin"))
        self.root = Path(tempfile.mkdtemp(prefix="quotegate-"))
        self.secret = secrets.token_hex(32)
        self.rest_port = int(os.environ.get("REST_PORT", "3001"))
        self.admin_port = self.rest_port + 1
        self.rest: subprocess.Popen | None = None

    def start(self) -> None:
        data = self.root / "db"
        # Small WAL segments: the whole cluster has to fit in a 64 MB tmpfs.
        self._run(self.bin / "initdb", "-D", data, "-U", "postgres", "--auth=trust",
                  "--wal-segsize=1", "--no-sync")
        opts = (f"-c listen_addresses='' -k {self.root} -c fsync=off -c wal_level=minimal "
                "-c max_wal_senders=0 -c min_wal_size=2MB -c max_wal_size=8MB "
                "-c shared_buffers=32MB -c max_connections=20 -c jit=off "
                "-c temp_file_limit=8MB")
        self._run(self.bin / "pg_ctl", "-D", data, "-l", self.root / "pg.log", "-o", opts, "-w",
                  "start")
        self.sql((HERE / "schema.sql").read_text(), user="postgres")
        from .changes import BASE_SETUP

        self.sql(BASE_SETUP)
        self.baseline = self.fingerprint()
        env = {
            **os.environ,
            "PGRST_DB_URI": f"postgresql://authenticator@/postgres?host={self.root}",
            "PGRST_DB_SCHEMAS": "public",
            "PGRST_DB_ANON_ROLE": "anon",
            "PGRST_JWT_SECRET": self.secret,
            "PGRST_SERVER_HOST": "127.0.0.1",
            "PGRST_SERVER_PORT": str(self.rest_port),
            "PGRST_ADMIN_SERVER_PORT": str(self.admin_port),
            "PGRST_DB_POOL": "4",
            "PGRST_LOG_LEVEL": "crit",
        }
        self._env = env
        self.rest = subprocess.Popen(["postgrest"], env=env)
        self._wait_ready()

    def stop(self) -> None:
        if self.rest:
            self.rest.terminate()
            self.rest.wait(timeout=10)
        subprocess.run([self.bin / "pg_ctl", "-D", self.root / "db", "-m", "immediate", "stop"],
                       capture_output=True)
        shutil.rmtree(self.root, ignore_errors=True)

    def _run(self, *cmd) -> str:
        done = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=120)
        if done.returncode:
            raise RuntimeError(done.stderr.strip()[-500:])
        return done.stdout

    def sql(self, statements: str, user: str = "api_owner", single_tx: bool = True) -> str:
        """Runs as the non-superuser schema owner unless the boot script asks otherwise."""
        args = [self.bin / "psql", "-h", self.root, "-U", user, "-d", "postgres", "-X", "-q",
                "-At", "-v", "ON_ERROR_STOP=1"]
        if single_tx:
            args.append("-1")
        done = subprocess.run([str(a) for a in args], input=statements, capture_output=True,
                              text=True, timeout=30)
        if done.returncode:
            raise RuntimeError(done.stderr.strip()[-300:])
        return done.stdout.strip()

    def fingerprint(self) -> str:
        """Everything a change or a proposed fix could leave behind."""
        return self.sql(FINGERPRINT, user="postgres")

    def reset(self) -> None:
        from .changes import BASE_SETUP

        self.sql("DROP SCHEMA public CASCADE; CREATE SCHEMA public;", user="postgres")
        schema = (HERE / "schema.sql").read_text()
        body = "\n".join(line for line in schema.splitlines()
                         if not line.startswith(("CREATE ROLE", "ALTER ROLE", "GRANT anon")))
        self.sql(body, user="postgres")
        self.sql(BASE_SETUP)
        self.baseline = self.fingerprint()
        self.reload()

    def reload(self) -> None:
        # Restarting is the one way to know the schema cache matches the database.
        assert self.rest
        self.rest.terminate()
        self.rest.wait(timeout=10)
        self.rest = subprocess.Popen(["postgrest"], env=self._env)
        self._wait_ready()

    def _wait_ready(self) -> None:
        url = f"http://127.0.0.1:{self.admin_port}/ready"
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(url, timeout=1):
                    return
            except (urllib.error.URLError, OSError):
                time.sleep(0.05)
        raise RuntimeError("PostgREST did not become ready")

    def token(self, caller: str) -> str:
        if caller == "anon":
            return ""
        return jwt(self.secret, {"role": "agent", "agency_id": int(caller.removeprefix("agency"))})
