"""A replication task: reads the source's change log and applies it to the reporting database, by the task's settings."""

import json
from dataclasses import dataclass, field, replace

import psycopg
from psycopg import sql

from .decode import UNCHANGED, Change, parse
from .files import Endpoint, Mappings, Settings

LOBS = ("text", "json", "jsonb", "xml", "bytea", "character varying")
ID = sql.Identifier


@dataclass
class Table:
    oid: int
    name: str
    cols: list[dict]
    pk: list[str]
    state: str = "Table completed"
    inserts: int = 0
    updates: int = 0
    deletes: int = 0
    ddls: int = 0
    loaded: int = 0


@dataclass
class Event:
    """Something the comparison later needs in order to say why a table is wrong."""

    kind: str
    table: str
    audit: int = 0
    column: str = ""
    error: str = ""
    code: str = ""
    log: str = ""


@dataclass
class Task:
    source: psycopg.Connection
    target: psycopg.Connection
    slot: str
    mappings: Mappings
    settings: Settings
    endpoint: Endpoint
    tables: dict[int, Table] = field(default_factory=dict)
    events: list[Event] = field(default_factory=list)
    log: list[str] = field(default_factory=list)
    audit: int = 0

    def attach(self) -> None:
        """Take over the tables that last night's full load already copied."""
        for t in self.catalog():
            if self.mappings.selects(t.name):
                self.tables[t.oid] = t
                t.loaded = self.source.execute(sql.SQL("SELECT count(*) FROM {}").format(ID(t.name))).fetchone()[0]

    def catalog(self) -> list[Table]:
        q = (
            "SELECT oid::bigint, relname, table_columns(oid), table_key(oid) FROM pg_class WHERE relkind = 'r'"
            " AND relnamespace = 'public'::regnamespace AND relname NOT LIKE 'awsdms%' ORDER BY relname"
        )
        return [Table(*r) for r in self.source.execute(q)]

    def by_name(self, name: str) -> Table | None:
        return next((t for t in self.tables.values() if t.name == name), None)

    # The change log

    def drain(self) -> int:
        n = 0
        rows = self.source.execute(
            "SELECT data FROM pg_logical_slot_get_changes(%s, NULL, NULL, 'include-xids', '0')", [self.slot]
        ).fetchall()
        for (line,) in rows:
            change = parse(line)
            if change is None:
                continue
            n += 1
            if change.table == "awsdms_ddl_audit":
                if self.endpoint.CaptureDdls:
                    self.ddl(change.new)
            else:
                for name in (change.table, *change.more):
                    self.apply(replace(change, table=name))
        return n

    def ddl(self, row: dict) -> None:
        self.audit, oid, name = int(row["id"]), int(row["relid"]), str(row["relname"])
        policy = self.settings.ChangeProcessingDdlHandlingPolicy
        old = self.tables.get(oid)
        if row["cols"] is None:
            if old:
                del self.tables[oid]
                if policy.HandleSourceTableDropped and old.state != "Table error":
                    old.ddls += 1
                    self.tables[oid] = old
                    if self.change(old, "drop_table", "", sql.SQL("DROP TABLE {}").format(ID(name))):
                        del self.tables[oid]
            return
        new = Table(oid, name, json.loads(str(row["cols"])), json.loads(str(row["pk"])))
        if old is None:
            if not self.mappings.selects(name):
                self.events.append(Event("not_selected", name, self.audit))
                return
            self.tables[oid] = new
            self.create(new)
            return
        before, was = {c["n"]: c for c in old.cols}, old.name
        old.name, old.cols, old.pk = name, new.cols, new.pk
        old.ddls += 1
        self.events.append(Event("altered", name, self.audit))
        if old.state == "Table error" or not policy.HandleSourceTableAltered:
            return
        if was != name and not self.change(
            old, "rename_table", "", sql.SQL("ALTER TABLE {} RENAME TO {}").format(ID(was), ID(name))
        ):
            return
        at = sql.SQL("ALTER TABLE {} ").format(ID(name))
        after = {c["n"]: c for c in new.cols}
        for n, c in before.items():
            if not self.mappings.keeps(name, c["name"]):
                continue
            if n not in after:
                ok = self.change(old, "drop_column", c["name"], at + sql.SQL("DROP COLUMN {}").format(ID(c["name"])))
            else:
                ok, d = True, after[n]
                if d["name"] != c["name"]:
                    ok = self.change(
                        old,
                        "rename_column",
                        d["name"],
                        at + sql.SQL("RENAME COLUMN {} TO {}").format(ID(c["name"]), ID(d["name"])),
                    )
                if ok and self.type(d) != self.type(c):
                    ok = self.change(
                        old,
                        "alter_type",
                        d["name"],
                        at + sql.SQL("ALTER COLUMN {} TYPE {}").format(ID(d["name"]), sql.SQL(self.type(d))),
                    )
            if not ok:
                return
        for n, c in after.items():
            if (
                n not in before
                and self.mappings.keeps(name, c["name"])
                and not self.change(
                    old,
                    "add_column",
                    c["name"],
                    at + sql.SQL("ADD COLUMN {} {}").format(ID(c["name"]), sql.SQL(self.type(c))),
                )
            ):
                return

    def type(self, col: dict) -> str:
        return "character varying(5)" if col["type"] == "boolean" and not self.endpoint.MapBooleanAsBoolean else col["type"]

    def create(self, t: Table) -> bool:
        parts = [
            sql.SQL("{} {}").format(ID(c["name"]), sql.SQL(self.type(c)))
            for c in t.cols
            if self.mappings.keeps(t.name, c["name"])
        ]
        if t.pk:
            parts.append(sql.SQL("PRIMARY KEY ({})").format(sql.SQL(", ").join(map(ID, t.pk))))
        return self.change(t, "create_table", "", sql.SQL("CREATE TABLE {} ({})").format(ID(t.name), sql.SQL(", ").join(parts)))

    def change(self, t: Table, kind: str, column: str, statement: sql.Composable) -> bool:
        """Run DDL on the reporting side. A refusal there suspends the table, and the task goes on without it."""
        try:
            self.target.execute(statement)
        except psycopg.Error as e:
            self.suspend(t, kind, column, e)
            return False
        self.events.append(Event(kind, t.name, self.audit, column))
        return True

    def suspend(self, t: Table, kind: str, column: str, e: psycopg.Error) -> None:
        t.state = "Table error"
        said = (e.diag.message_primary or str(e)).strip()
        self.say("E", f"RetCode: SQL_ERROR  SqlState: {e.sqlstate}  Message: ERROR: {said}")
        line = self.say("E", f"Table 'public'.'{t.name}' was errored/suspended")
        self.events.append(Event("suspended", t.name, self.audit, column, said, e.sqlstate or "", line))
        self.events[-1].kind = f"suspended:{kind}"

    def say(self, level: str, text: str) -> str:
        line = f"[TARGET_APPLY    ]{level}:  {text}"
        self.log.append(line)
        return line

    # Rows

    def value(self, t: Table, col: dict, v: str | None, key: str) -> str | None:
        meta = self.settings.TargetMetadata
        if v is None or col["type"] not in LOBS:
            return v
        if not meta.SupportLobs:
            return None
        limit = meta.LobMaxSize * 1024
        raw = v.encode()
        if not meta.FullLobMode and len(raw) > limit:
            line = self.say(
                "W",
                f"LOB of {len(raw)} bytes was truncated to {limit} bytes, table 'public'.'{t.name}', "
                f"column '{col['name']}', {key}",
            )
            self.events.append(Event("cut", t.name, self.audit, col["name"], log=line))
            return raw[:limit].decode(errors="ignore")
        return v

    def apply(self, ch: Change) -> None:
        t = self.by_name(ch.table)
        if t is None or t.state == "Table error":
            return
        cols = {c["name"]: c for c in t.cols if self.mappings.keeps(t.name, c["name"])}
        name = ID(t.name)
        if ch.kind == "TRUNCATE":
            if self.settings.ChangeProcessingDdlHandlingPolicy.HandleSourceTableTruncated:
                self.change(t, "truncate", "", sql.SQL("TRUNCATE {}").format(name))
            return
        if ch.kind == "UPDATE" and any(k in ch.old and ch.old[k] != ch.new.get(k) for k in t.pk):
            keys = ", ".join(f"{k}={ch.old.get(k)}" for k in t.pk)
            line = self.say("W", f"UPDATE on 'public'.'{t.name}' ({keys}) matched no row")
            self.events.append(Event("key_changed", t.name, self.audit, log=line))
            return
        seen = {k: v for k, v in (ch.old or ch.new).items() if v is not UNCHANGED and v is not None}
        key = {k: seen[k] for k in t.pk if k in seen}
        if not t.pk or len(key) < len(t.pk):
            key = {k: v for k, v in ch.old.items() if v is not None and k in cols}
        label = ", ".join(f"{k}={v}" for k, v in key.items()) if t.pk else "no key"
        if ch.kind != "INSERT" and not key:
            line = self.say("W", f"{ch.kind} on 'public'.'{t.name}' ignored: the table has no primary key")
            self.events.append(Event("no_key", t.name, self.audit, ch.kind, log=line))
            return
        new = {k: self.value(t, cols[k], v, label) for k, v in ch.new.items() if k in cols and v is not UNCHANGED}
        where = sql.SQL(" AND ").join(sql.SQL("{} = %s").format(ID(k)) for k in key)
        if ch.kind == "INSERT":
            q = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                name, sql.SQL(", ").join(map(ID, new)), sql.SQL(", ").join([sql.Placeholder()] * len(new))
            )
            args = list(new.values())
        elif ch.kind == "UPDATE":
            sets = sql.SQL(", ").join(sql.SQL("{} = %s").format(ID(k)) for k in new)
            q = sql.SQL("UPDATE {} SET {} WHERE ").format(name, sets) + where
            args = [*new.values(), *key.values()]
        else:
            q, args = sql.SQL("DELETE FROM {} WHERE ").format(name) + where, list(key.values())
        try:
            hit = self.target.execute(q, args).rowcount
        except psycopg.Error as e:
            if self.settings.ErrorBehavior.DataErrorPolicy == "SUSPEND_TABLE" or e.sqlstate in ("42703", "42P01"):
                self.suspend(t, "row", "", e)
                return
            line = self.say(
                "E",
                f"{ch.kind} on 'public'.'{t.name}' ({label}) not applied  SqlState: {e.sqlstate}  "
                f"Message: ERROR: {e.diag.message_primary}",
            )
            self.events.append(Event("row_error", t.name, self.audit, ch.kind, str(e.diag.message_primary), log=line))
            return
        if not hit:
            self.say("W", f"{ch.kind} on 'public'.'{t.name}' ({label}) matched no row")
        counter = {"INSERT": "inserts", "UPDATE": "updates", "DELETE": "deletes"}[ch.kind]
        setattr(t, counter, getattr(t, counter) + 1)

    def reload(self, name: str, during) -> str:
        """Empty one table and copy it again. Returns why it could not be done, or an empty string."""
        if not self.mappings.selects(name):
            return "the table mappings do not select it"
        now = next((c for c in self.catalog() if c.name == name), None)
        if now is None:
            return "the source has no such table"
        # A table that was dropped and made again under the same name is another table.
        self.tables = {k: x for k, x in self.tables.items() if x.name != name or k == now.oid}
        t = self.by_name(name)
        if t is None:
            t = self.tables[now.oid] = now
            t.loaded = 0
        # Values cut or refused before this load are replaced by it.
        gone = ("cut", "row_error", "no_key", "key_changed")
        self.events = [e for e in self.events if e.table != name or not e.kind.startswith((*gone, "suspended"))]
        t.state, t.loaded = "Table completed", 0
        if not self.target.execute("SELECT to_regclass(%s)", [f'"{name}"']).fetchone()[0] and not self.create(t):
            return "the reporting database refused to create it"
        self.target.execute(sql.SQL("TRUNCATE {}").format(ID(name)))
        during()
        cols = [c for c in t.cols if self.mappings.keeps(name, c["name"])]
        names = sql.SQL(", ").join(ID(c["name"]) for c in cols)
        read = sql.SQL(", ").join(sql.SQL("{}::text").format(ID(c["name"])) for c in cols)
        q = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
            ID(name), names, sql.SQL(", ").join([sql.Placeholder()] * len(cols))
        )
        rows = self.source.execute(sql.SQL("SELECT {} FROM {}").format(read, ID(name))).fetchall()
        data = [[self.value(t, c, v, f"{cols[0]['name']}={row[0]}") for c, v in zip(cols, row, strict=True)] for row in rows]
        try:
            with self.target.cursor() as cur:
                cur.executemany(q, data)
        except psycopg.Error as e:
            self.suspend(t, "load", "", e)
            return f"the reporting database refused the rows: {e.diag.message_primary}"
        t.loaded = len(data)
        return ""
