"""Versioned claim-line store. Writing the same or an older version again changes nothing."""

from __future__ import annotations

import sqlite3

SCHEMA = """
create table member(member_id text primary key, practice text not null);
create table claim_line(claim_id text, line int, version int not null, member_id text not null, service_date text not null,
  setting text not null, paid_cents int not null, cancelled int not null, source text not null, primary key(claim_id, line));
create table file_load(sha text primary key, name text not null, records int not null);
create table audit(n integer primary key, kind text not null, detail text not null);
"""


class Store:
    def __init__(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def log(self, kind: str, detail: str) -> None:
        self.db.execute("insert into audit(kind, detail) values(?,?)", (kind, detail))

    def upsert_member(self, member_id: str, practice: str) -> str:
        self.db.execute("insert into member values(?,?) on conflict(member_id) do update set practice=excluded.practice", (member_id, practice))
        return "applied"

    def has_member(self, member_id: str) -> bool:
        return self.db.execute("select 1 from member where member_id=?", (member_id,)).fetchone() is not None

    def upsert_claim(self, c: dict, source: str) -> str:
        cur = self.db.execute(
            """insert into claim_line values(:claim_id,:line,:version,:member_id,:service_date,:setting,:paid_cents,:cancelled,:source)
            on conflict(claim_id,line) do update set version=excluded.version, member_id=excluded.member_id, service_date=excluded.service_date,
              setting=excluded.setting, paid_cents=excluded.paid_cents, cancelled=excluded.cancelled, source=excluded.source
            where excluded.version > claim_line.version""",
            {**c, "source": source},
        )
        return "applied" if cur.rowcount else "no-op (already at this version or newer)"

    def rows(self, sql: str, *args) -> list[dict]:
        return [dict(r) for r in self.db.execute(sql, args)]

    def panel(self) -> list[dict]:
        return self.rows(
            """select m.practice, count(distinct m.member_id) members, count(c.claim_id) live_lines,
              coalesce(sum(c.paid_cents),0) paid_cents, coalesce(sum(case when c.setting='emergency' then 1 else 0 end),0) emergency_lines
            from member m left join claim_line c on c.member_id=m.member_id and c.cancelled=0 group by m.practice order by m.practice"""
        )
