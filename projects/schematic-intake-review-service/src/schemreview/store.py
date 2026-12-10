"""Design records in Postgres (DATABASE_URL) or SQLite; uploaded files in S3 (S3_BUCKET) or on disk."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

SCHEMA = [
    "CREATE TABLE IF NOT EXISTS designs (id TEXT PRIMARY KEY, name TEXT NOT NULL, file_sha TEXT NOT NULL, "
    "created DOUBLE PRECISION NOT NULL)",
    "CREATE TABLE IF NOT EXISTS parts (design_id TEXT NOT NULL, ref TEXT NOT NULL, value TEXT NOT NULL, "
    "footprint TEXT NOT NULL, fields TEXT NOT NULL, PRIMARY KEY (design_id, ref))",
    "CREATE TABLE IF NOT EXISTS pins (design_id TEXT NOT NULL, net TEXT NOT NULL, ref TEXT NOT NULL, "
    "pin TEXT NOT NULL, function TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS proposals (id TEXT PRIMARY KEY, design_id TEXT NOT NULL, finding_id TEXT NOT NULL, "
    "body TEXT NOT NULL, status TEXT NOT NULL, created DOUBLE PRECISION NOT NULL)",
]


class Store:
    def __init__(self, url: str | None = None, blob_dir: str | None = None):
        self.url = url if url is not None else os.environ.get("DATABASE_URL", "")
        self.postgres = self.url.startswith(("postgres://", "postgresql://"))
        self.blob_dir = Path(blob_dir or os.environ.get("BLOB_DIR", "/tmp/schemreview-blobs"))
        self.bucket = os.environ.get("S3_BUCKET", "")
        self.path = self.url or os.environ.get("SQLITE_PATH", "/tmp/schemreview.db")
        self.lock = threading.RLock()
        with self.tx() as run:
            for statement in SCHEMA:
                run(statement)

    @property
    def backend(self) -> str:
        return "postgres" if self.postgres else "sqlite"

    @property
    def blobs(self) -> str:
        return "s3" if self.bucket else "disk"

    @contextmanager
    def tx(self):
        with self.lock:
            if self.postgres:
                import psycopg

                with psycopg.connect(self.url) as con:
                    yield lambda sql, args=(): con.execute(sql.replace("?", "%s"), args)
            else:
                con = sqlite3.connect(self.path)
                try:
                    with con:
                        yield con.execute
                finally:
                    con.close()

    def _s3(self):
        import boto3

        return boto3.client("s3")

    def put_file(self, text: str) -> str:
        data = text.encode()
        sha = hashlib.sha256(data).hexdigest()
        if self.bucket:
            self._s3().put_object(Bucket=self.bucket, Key=f"netlists/{sha}.net", Body=data)
        else:
            self.blob_dir.mkdir(parents=True, exist_ok=True)
            (self.blob_dir / f"{sha}.net").write_bytes(data)
        return sha

    def _write_design(self, run, design_id: str, design: dict) -> None:
        run("DELETE FROM parts WHERE design_id = ?", (design_id,))
        run("DELETE FROM pins WHERE design_id = ?", (design_id,))
        for ref, p in design["parts"].items():
            run("INSERT INTO parts VALUES (?, ?, ?, ?, ?)",
                (design_id, ref, p["value"], p["footprint"], json.dumps(p["fields"])))
        for net, pins in design["nets"].items():
            for p in pins:
                run("INSERT INTO pins VALUES (?, ?, ?, ?, ?)", (design_id, net, p["ref"], p["pin"], p["function"]))

    def create(self, name: str, text: str, design: dict, keep: int = 200) -> str:
        design_id = uuid.uuid4().hex
        sha = self.put_file(text)
        with self.tx() as run:
            run("INSERT INTO designs VALUES (?, ?, ?, ?)", (design_id, name[:80], sha, time.time()))
            self._write_design(run, design_id, design)
            # The public demo keeps only the newest designs so a small box cannot fill up.
            old = run("SELECT id FROM designs ORDER BY created DESC LIMIT 1000 OFFSET ?", (keep,)).fetchall()
            for (gone,) in old:
                for table, column in (("parts", "design_id"), ("pins", "design_id"),
                                      ("proposals", "design_id"), ("designs", "id")):
                    run(f"DELETE FROM {table} WHERE {column} = ?", (gone,))
        return design_id

    def load(self, design_id: str) -> dict | None:
        with self.tx() as run:
            head = run("SELECT name, file_sha FROM designs WHERE id = ?", (design_id,)).fetchone()
            if head is None:
                return None
            rows = run("SELECT ref, value, footprint, fields FROM parts WHERE design_id = ?", (design_id,)).fetchall()
            parts = {ref: {"value": v, "footprint": f, "fields": json.loads(j)} for ref, v, f, j in rows}
            nets: dict[str, list] = {}
            for net, ref, pin, function in run(
                    "SELECT net, ref, pin, function FROM pins WHERE design_id = ?", (design_id,)).fetchall():
                nets.setdefault(net, []).append({"ref": ref, "pin": pin, "function": function})
        return {"id": design_id, "name": head[0], "file_sha": head[1], "parts": parts, "nets": nets}

    def add_proposal(self, design_id: str, finding_id: str, body: dict) -> str:
        proposal_id = uuid.uuid4().hex
        with self.tx() as run:
            run("INSERT INTO proposals VALUES (?, ?, ?, ?, ?, ?)",
                (proposal_id, design_id, finding_id, json.dumps(body), "pending", time.time()))
        return proposal_id

    def proposal(self, proposal_id: str) -> dict | None:
        with self.tx() as run:
            row = run("SELECT design_id, finding_id, body, status FROM proposals WHERE id = ?",
                      (proposal_id,)).fetchone()
        if row is None:
            return None
        return {"id": proposal_id, "design_id": row[0], "finding_id": row[1], **json.loads(row[2]), "status": row[3]}

    def proposals(self, design_id: str) -> list[dict]:
        with self.tx() as run:
            rows = run("SELECT id FROM proposals WHERE design_id = ? ORDER BY created", (design_id,)).fetchall()
        return [self.proposal(r[0]) for r in rows]

    def decide(self, proposal_id: str, status: str, design: dict | None = None) -> bool:
        """Moves a pending proposal once; False if someone already decided it."""
        with self.tx() as run:
            changed = run("UPDATE proposals SET status = ? WHERE id = ? AND status = 'pending'",
                          (status, proposal_id)).rowcount
            if changed and design is not None:
                self._write_design(run, design["id"], design)
        return bool(changed)
