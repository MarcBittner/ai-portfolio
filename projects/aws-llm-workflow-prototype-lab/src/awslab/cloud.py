"""In-memory stand-ins with the shape of the boto3 calls the workflow makes.

Swapping `Cloud` for real `boto3.client` objects changes only the constructor; the
stage code calls `put_object`, `send_message`, `put_item` and `query` by those names.
"""

import sqlite3
from collections import defaultdict


class Cloud:
    def __init__(self):
        self.s3: dict[str, bytes] = {}
        self.table: dict[str, dict] = {}
        self.dlq: list[dict] = []
        self.calls: dict[str, int] = defaultdict(int)
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("create table reports (id text primary key, site text, priority int, label text)")

    def put_object(self, key: str, body: bytes):
        self.calls["s3.put_object"] += 1
        self.s3[key] = body

    def put_item(self, item: dict, idem: str | None = None):
        self.calls["dynamodb.put_item"] += 1
        if idem and idem in self.table:
            return False
        self.table[idem or item["id"]] = item
        return True

    def send_message(self, body: dict):
        self.calls["sqs.send_message"] += 1
        self.dlq.append(body)

    def insert_row(self, row: tuple):
        self.calls["athena.load"] += 1
        self.db.execute("insert or replace into reports values (?,?,?,?)", row)

    def query(self, sql: str, args: tuple = ()):
        self.calls["athena.query"] += 1
        return self.db.execute(sql, args).fetchall()
