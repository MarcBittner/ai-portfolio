"""The accepted coverage table. Loading a file twice, or an old file late, must not do harm."""

import sqlite3

from .engine import Row

SCHEMA = """
CREATE TABLE coverage (
  integration TEXT, member_id TEXT, plan TEXT, tier TEXT, effective_date TEXT, end_date TEXT, premium INTEGER,
  as_of TEXT NOT NULL, PRIMARY KEY (integration, member_id)
) WITHOUT ROWID;
CREATE TABLE applied (load_key TEXT PRIMARY KEY, integration TEXT, rows_written INTEGER) WITHOUT ROWID;
CREATE TEMP TABLE incoming (member_id TEXT PRIMARY KEY, plan, tier, effective_date, end_date, premium);
"""
OLDER = """
SELECT count(*) FROM incoming i JOIN coverage c ON c.integration = :integration AND c.member_id = i.member_id
WHERE c.as_of > :day
"""
UPSERT = """
INSERT INTO coverage
SELECT :integration, member_id, plan, tier, effective_date, end_date, premium, :day FROM incoming WHERE true
ON CONFLICT (integration, member_id) DO UPDATE SET
  plan = excluded.plan, tier = excluded.tier, effective_date = excluded.effective_date,
  end_date = excluded.end_date, premium = excluded.premium, as_of = excluded.as_of
WHERE excluded.as_of >= coverage.as_of
  AND (coverage.plan, coverage.tier, coverage.effective_date, coverage.end_date, coverage.premium)
      IS NOT (excluded.plan, excluded.tier, excluded.effective_date, excluded.end_date, excluded.premium)
"""
END_ABSENT = """
UPDATE coverage SET end_date = :day, as_of = :day
WHERE integration = :integration AND end_date IS NULL AND as_of <= :day
  AND member_id NOT IN (SELECT member_id FROM incoming)
"""


class Ledger:
    def __init__(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        self.db.executescript(SCHEMA)

    def seed(self, integration: str, rows: dict[str, Row], as_of: dict[str, str]):
        self.db.executemany(
            "INSERT INTO coverage VALUES (?,?,?,?,?,?,?,?)",
            [(integration, m, r.plan, r.tier, r.effective_date, r.end_date, r.premium, as_of[m]) for m, r in rows.items()],
        )

    def load(self, integration: str, file_name: str, day: str, mode: str, version: str, rows: dict[str, Row]) -> dict:
        key = f"{integration}|{file_name}|{version}"
        args = {"integration": integration, "day": day}
        self.db.execute("BEGIN")
        try:
            if self.db.execute("SELECT 1 FROM applied WHERE load_key = ?", (key,)).fetchone():
                self.db.execute("ROLLBACK")
                return {"already": True, "written": 0, "kept_newer": 0}
            self.db.execute("DELETE FROM incoming")
            self.db.executemany(
                "INSERT INTO incoming VALUES (?,?,?,?,?,?)",
                [(m, r.plan, r.tier, r.effective_date, r.end_date, r.premium) for m, r in rows.items()],
            )
            kept = self.db.execute(OLDER, args).fetchone()[0]
            written = self.db.execute(UPSERT, args).rowcount
            if mode == "full":
                written += self.db.execute(END_ABSENT, args).rowcount
            self.db.execute("INSERT INTO applied VALUES (?,?,?)", (key, integration, written))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return {"already": False, "written": written, "kept_newer": kept}

    def rows(self, integration: str) -> dict[str, Row]:
        cur = self.db.execute(
            "SELECT member_id, plan, tier, effective_date, end_date, premium FROM coverage WHERE integration = ?",
            (integration,),
        )
        return {m: Row(*rest) for m, *rest in cur}

    def close(self):
        self.db.close()
