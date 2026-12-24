"""What the case system does on the morning after the release. It only uses what the new tables allow."""

import json
import uuid
from collections import Counter
from datetime import date, datetime, timedelta

import psycopg
from psycopg import sql

from .replicator import LOBS
from .sample import TABLES

ID = sql.Identifier
LONG = 41 * 1024
KNOWN = {
    "employers": {"employer_id", "trade_name", "industry"},
    "investigators": {"investigator_id", "full_name", "district"},
    "cases": {"case_id", "employer_id", "investigator_id", "district", "status", "opened_on"},
    "back_wages": {"wage_id", "case_id", "amount", "paid_on"},
    "case_notes": {"note_id", "case_id", "body"},
}


def long_note() -> str:
    end = "Agreement signed."
    text = "Interview with the night shift, written down word for word. "
    room = LONG - len(end) - 1
    return (text * (room // len(text))).ljust(room, "-") + " " + end


class Work:
    def __init__(self, conn: psycopg.Connection, round_: int = 1):
        self.c, self.round = conn, round_
        self.done: Counter = Counter()
        self.refused: list[str] = []

    def tables(self) -> dict[str, tuple[list[dict], list[str]]]:
        q = (
            "SELECT relname, table_columns(oid), table_key(oid) FROM pg_class WHERE relkind = 'r'"
            " AND relnamespace = 'public'::regnamespace AND relname NOT LIKE 'awsdms%' ORDER BY oid"
        )
        return {n: (cols, pk) for n, cols, pk in self.c.execute(q)}

    def run(self) -> None:
        now = self.tables()
        for name in TABLES:
            if name in now:
                self.known(name, *now[name])
        for name, (cols, pk) in now.items():
            if name not in TABLES:
                self.unknown(name, cols, pk)

    def tell(self, kind: str, query: sql.Composable, args: list, quiet: bool = False) -> bool:
        try:
            self.done[kind] += self.c.execute(query, args).rowcount
            return True
        except psycopg.Error as e:
            said = (e.diag.message_primary or str(e)).strip()
            if not quiet and said not in self.refused:
                self.refused.append(said)
            return False

    def value(self, col: dict, n: int, pk: list[str], table: str):
        kind = col["type"]
        if col["refs"]:
            t, k = col["refs"]
            row = self.c.execute(
                sql.SQL("SELECT {k} FROM {t} ORDER BY {k} OFFSET %s % greatest((SELECT count(*) FROM {t}), 1) LIMIT 1")
                .format(k=ID(k), t=ID(t))
                .as_string(self.c)
                .replace("% greatest", "%% greatest"),
                [n * 7],
            ).fetchone()
            return row[0] if row else None
        if kind in ("integer", "bigint", "smallint"):
            if col["name"] in pk:
                return self.c.execute(
                    sql.SQL("SELECT coalesce(max({}), 0) + 1 FROM {}").format(ID(col["name"]), ID(table))
                ).fetchone()[0]
            return n
        if kind.startswith("numeric") or kind in ("real", "double precision"):
            return f"{n}.5" if not kind.endswith(",0)") else n
        if kind == "boolean":
            return n % 2 == 0
        if kind == "date":
            return date(2026, 12, 1) + timedelta(days=n)
        if kind.startswith("timestamp"):
            return datetime(2026, 12, 1, 9) + timedelta(hours=n)
        if kind == "uuid":
            return str(uuid.UUID(int=n))
        if kind in ("json", "jsonb"):
            return json.dumps({"text": long_note()} if n == 1 else {"n": n})
        if kind == "bytea":
            return b"\x01" * (LONG if n == 1 else 8)
        if kind in LOBS:
            return long_note() if n == 1 else f"Text {n}"
        if kind.startswith("character"):
            size = int(kind.partition("(")[2].rstrip(")") or 1)
            return f"Entry {n}"[:size]
        return None

    def insert(self, name: str, cols: list[dict], pk: list[str], n: int, hints: dict, quiet: bool = False) -> bool:
        row = {}
        for c in cols:
            if c["name"] in hints:
                row[c["name"]] = hints[c["name"]]
            elif not c["made"] and (c["default"] is None or c["type"] in LOBS):
                row[c["name"]] = self.value(c, n, pk, name)
        q = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
            ID(name), sql.SQL(", ").join(map(ID, row)), sql.SQL(", ").join([sql.Placeholder()] * len(row))
        )
        if not row:
            q = sql.SQL("INSERT INTO {} DEFAULT VALUES").format(ID(name))
        return self.tell("written", q, list(row.values()), quiet)

    def known(self, name: str, cols: list[dict], pk: list[str]) -> None:
        r = self.round
        have = {c["name"] for c in cols}
        fresh = [c for c in cols if c["name"] not in KNOWN[name] and not c["made"] and c["default"] is None]
        if name == "cases":
            who = self.c.execute("SELECT * FROM investigators ORDER BY 1").fetchall()
            for n in range(1, 7):
                w = who[(n * 5 + r) % len(who)]
                hints = {"investigator_id": w[0], "district": w[2], "status": "Open", "opened_on": date(2026, 12, r)}
                self.insert(name, cols, pk, n, {k: v for k, v in hints.items() if k in have})
            if {"status", "case_id"} <= have:
                self.tell(
                    "changed",
                    sql.SQL(
                        "UPDATE cases SET status = 'Closed' WHERE case_id IN (SELECT case_id FROM cases"
                        " WHERE status = 'Open' ORDER BY case_id LIMIT 4)"
                    ),
                    [],
                )
        elif name == "back_wages" and {"wage_id", "case_id", "amount", "paid_on"} <= have:
            for n, amount in enumerate(["1840.00", "12650.50", "733.25", "264900.00", "90.10"], 1):
                self.insert(name, cols, pk, n + r, {"amount": amount, "paid_on": None})
            self.insert(name, cols, pk, 9, {"amount": "1250000.00", "paid_on": None}, quiet=True)
            self.tell(
                "changed",
                sql.SQL(
                    "UPDATE back_wages SET paid_on = DATE '2026-12-02' WHERE wage_id IN (SELECT wage_id"
                    " FROM back_wages WHERE paid_on IS NULL ORDER BY wage_id LIMIT 6)"
                ),
                [],
            )
        elif name == "case_notes" and "body" in have:
            for n in range(1, 6):
                self.insert(name, cols, pk, n + r, {"body": "Called the owner back. Waiting for time sheets."})
            for n in (11, 12):
                if not self.insert(name, cols, pk, n + r, {"body": long_note()}, quiet=True):
                    self.insert(name, cols, pk, n + r, {"body": "Summary of the interview. Agreement signed."})
        if fresh and pk:
            keys = self.c.execute(
                sql.SQL("SELECT {} FROM {} ORDER BY 1 LIMIT 3").format(sql.SQL(", ").join(map(ID, pk)), ID(name))
            ).fetchall()
            for n, key in enumerate(keys, 1):
                q = sql.SQL("UPDATE {} SET {} WHERE {}").format(
                    ID(name),
                    sql.SQL(", ").join(sql.SQL("{} = %s").format(ID(c["name"])) for c in fresh),
                    sql.SQL(" AND ").join(sql.SQL("{} = %s").format(ID(k)) for k in pk),
                )
                self.tell("changed", q, [*(self.value(c, n, pk, name) for c in fresh), *key])

    def unknown(self, name: str, cols: list[dict], pk: list[str]) -> None:
        for n in range(1, 7):
            self.insert(name, cols, pk, n + 6 * (self.round - 1), {})
        first = [c for c in cols if not c["made"] and c["name"] not in pk and not c["refs"] and c["type"] not in LOBS]
        if first:
            c = first[-1]
            q = sql.SQL("UPDATE {t} SET {c} = %s WHERE ctid IN (SELECT ctid FROM {t} ORDER BY ctid LIMIT 2)").format(
                t=ID(name), c=ID(c["name"])
            )
            self.tell("changed", q, [self.value(c, 20 + self.round, [], name)])
        self.tell(
            "deleted",
            sql.SQL("DELETE FROM {t} WHERE ctid IN (SELECT ctid FROM {t} ORDER BY ctid DESC LIMIT 1)").format(t=ID(name)),
            [],
        )
