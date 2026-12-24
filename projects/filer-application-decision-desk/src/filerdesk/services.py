"""What a step may reach: the bucket and the database, each call held to that step's policy."""

from .asl import StepError
from .policy import DATABASE, SECRET, Policies

BUCKET = "submissions"


class Services:
    def __init__(self, store, policies: Policies, function: str, room: str):
        self.store, self.policies, self.function, self.room = store, policies, function, room

    def _may(self, action: str, resource: str):
        if not self.policies.allows(self.function, action, resource):
            what = resource.split(":::")[-1] if ":::" in resource else resource
            raise StepError("AccessDenied", f"{self.function} is not allowed {action} on {what}.")

    def _object(self, action: str, key: str):
        self._may(action, f"arn:aws:s3:::{BUCKET}/{key}")

    def get_version(self, key: str, version: int) -> str:
        self._object("s3:GetObjectVersion", key)
        return self._fetch("select body from objects where room = ? and key = ? and version = ?", key, version)

    def get(self, key: str) -> str:
        self._object("s3:GetObject", key)
        return self._fetch("select body from objects where room = ? and key = ? order by version desc limit 1", key)

    def _fetch(self, sql: str, *args) -> str:
        with self.store.read() as db:
            row = db.execute(sql, (self.room, *args)).fetchone()
        if row is None:
            raise StepError("S3.NoSuchKey", "The object is not in the bucket.")
        return row["body"]

    def put(self, key: str, body: str):
        self._object("s3:PutObject", key)
        with self.store.write() as db:
            put_object(db, self.room, key, body)

    def delete(self, key: str):
        self._object("s3:DeleteObject", key)
        with self.store.write() as db:
            db.execute("delete from objects where room = ? and key = ?", (self.room, key))

    def query(self, sql: str, args: tuple) -> list:
        self._may("secretsmanager:GetSecretValue", SECRET)
        self._may("rds-data:ExecuteStatement", DATABASE)
        with self.store.write() as db:
            return db.execute(sql, args).fetchall()


def put_object(db, room: str, key: str, body: str) -> int:
    sql = "select coalesce(max(version), 0) + 1 as v from objects where room = ? and key = ?"
    version = db.execute(sql, (room, key)).fetchone()["v"]
    db.execute("insert into objects values (?, ?, ?, ?)", (room, key, version, body))
    return version
