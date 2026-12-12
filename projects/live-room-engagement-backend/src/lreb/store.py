from __future__ import annotations

import threading
from collections import Counter
from typing import Any, Protocol


class Store(Protocol):
    backend: str

    def reset(self) -> None: ...
    def ensure_room(self, room_id: str, title: str, started_at: float, duration_s: int | None) -> None: ...
    def get_room(self, room_id: str) -> dict | None: ...
    def list_rooms(self) -> list[dict]: ...
    def get_reaction(self, room_id: str, user_id: str, event_id: str) -> dict | None: ...
    def add_reaction(self, room_id: str, user_id: str, event_id: str, kind: str, offset_ms: int) -> tuple[dict, bool]: ...
    def bulk_reactions(self, rows: list[tuple[str, str, str, str, int]]) -> None: ...
    def histogram(self, room_id: str, bin_s: int) -> list[tuple[int, int]]: ...
    def kind_counts(self, room_id: str) -> dict[str, int]: ...
    def add_clip(self, room_id: str, user_id: str, start_s: int, end_s: int, label: str) -> dict: ...
    def list_clips(self, room_id: str) -> list[dict]: ...
    def has_cohort(self, scenario: str) -> bool: ...
    def load_cohort(self, scenario: str, rows: list[tuple[int, str, bool, bool]]) -> None: ...
    def cohort_counts(self, scenario: str) -> dict[str, dict[str, int]]: ...


class MemStore:
    backend = "memory"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.rooms: dict[str, dict] = {}
        self.reactions: dict[tuple, dict] = {}
        self.clips: list[dict] = []
        self.cohorts: dict[str, list[tuple[int, str, bool, bool]]] = {}

    def ensure_room(self, room_id, title, started_at, duration_s):
        self.rooms.setdefault(room_id, {"id": room_id, "title": title, "started_at": started_at, "duration_s": duration_s})

    def get_room(self, room_id):
        return self.rooms.get(room_id)

    def list_rooms(self):
        return list(self.rooms.values())

    def get_reaction(self, room_id, user_id, event_id):
        return self.reactions.get((room_id, user_id, event_id))

    def add_reaction(self, room_id, user_id, event_id, kind, offset_ms):
        with self._lock:
            key = (room_id, user_id, event_id)
            if key in self.reactions:
                return self.reactions[key], False
            row = {"room_id": room_id, "user_id": user_id, "event_id": event_id, "kind": kind, "offset_ms": offset_ms}
            self.reactions[key] = row
            return row, True

    def bulk_reactions(self, rows):
        for room_id, user_id, event_id, kind, offset_ms in rows:
            self.add_reaction(room_id, user_id, event_id, kind, offset_ms)

    def histogram(self, room_id, bin_s):
        c = Counter(r["offset_ms"] // (bin_s * 1000) for r in self.reactions.values() if r["room_id"] == room_id)
        return sorted(c.items())

    def kind_counts(self, room_id):
        return dict(Counter(r["kind"] for r in self.reactions.values() if r["room_id"] == room_id))

    def add_clip(self, room_id, user_id, start_s, end_s, label):
        clip = {"id": len(self.clips) + 1, "room_id": room_id, "user_id": user_id,
                "start_s": start_s, "end_s": end_s, "label": label}
        self.clips.append(clip)
        return clip

    def list_clips(self, room_id):
        return [c for c in self.clips if c["room_id"] == room_id]

    def has_cohort(self, scenario):
        return scenario in self.cohorts

    def load_cohort(self, scenario, rows):
        self.cohorts[scenario] = rows

    def cohort_counts(self, scenario):
        out: dict[str, dict[str, int]] = {}
        for _uid, variant, joined, returned in self.cohorts.get(scenario, []):
            d = out.setdefault(variant, {"n": 0, "joined_d1": 0, "returned_w2": 0})
            d["n"] += 1
            d["joined_d1"] += joined
            d["returned_w2"] += returned
        return out


SCHEMA = """
CREATE TABLE IF NOT EXISTS rooms (
  id text PRIMARY KEY, title text NOT NULL, started_at double precision NOT NULL, duration_s int);
CREATE TABLE IF NOT EXISTS reactions (
  id bigserial PRIMARY KEY, room_id text NOT NULL REFERENCES rooms(id), user_id text NOT NULL,
  event_id text NOT NULL, kind text NOT NULL, offset_ms int NOT NULL,
  UNIQUE (room_id, user_id, event_id));
CREATE INDEX IF NOT EXISTS reactions_room_offset ON reactions (room_id, offset_ms);
CREATE TABLE IF NOT EXISTS clips (
  id bigserial PRIMARY KEY, room_id text NOT NULL REFERENCES rooms(id), user_id text NOT NULL,
  start_s int NOT NULL, end_s int NOT NULL, label text NOT NULL, created_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS exposures (
  scenario text NOT NULL, user_id int NOT NULL, variant text NOT NULL,
  joined_d1 boolean NOT NULL, returned_w2 boolean NOT NULL, PRIMARY KEY (scenario, user_id));
"""

_REACTION_COLS = "room_id, user_id, event_id, kind, offset_ms"


class PgStore:
    backend = "postgres"

    def __init__(self, dsn: str) -> None:
        import psycopg

        self._psycopg = psycopg
        self.dsn = dsn
        self._exec(SCHEMA)

    def _conn(self):
        return self._psycopg.connect(self.dsn, autocommit=True, row_factory=self._psycopg.rows.dict_row)

    def _exec(self, sql: str, params: Any = None, many: list | None = None, fetch: str | None = None):
        with self._conn() as c, c.cursor() as cur:
            if many is not None:
                cur.executemany(sql, many)
            else:
                cur.execute(sql, params)
            if fetch == "one":
                return cur.fetchone()
            if fetch == "all":
                return cur.fetchall()
            return None

    def reset(self) -> None:
        self._exec("TRUNCATE clips, reactions, rooms, exposures RESTART IDENTITY CASCADE")

    def ensure_room(self, room_id, title, started_at, duration_s):
        self._exec("INSERT INTO rooms VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                   (room_id, title, started_at, duration_s))

    def get_room(self, room_id):
        return self._exec("SELECT * FROM rooms WHERE id=%s", (room_id,), fetch="one")

    def list_rooms(self):
        return self._exec("SELECT * FROM rooms ORDER BY started_at", fetch="all")

    def get_reaction(self, room_id, user_id, event_id):
        return self._exec(f"SELECT {_REACTION_COLS} FROM reactions WHERE room_id=%s AND user_id=%s AND event_id=%s",
                          (room_id, user_id, event_id), fetch="one")

    def add_reaction(self, room_id, user_id, event_id, kind, offset_ms):
        row = self._exec(
            f"INSERT INTO reactions ({_REACTION_COLS}) VALUES (%s,%s,%s,%s,%s) "
            f"ON CONFLICT (room_id, user_id, event_id) DO NOTHING RETURNING {_REACTION_COLS}",
            (room_id, user_id, event_id, kind, offset_ms), fetch="one")
        if row:
            return row, True
        return self.get_reaction(room_id, user_id, event_id), False

    def bulk_reactions(self, rows):
        self._exec(f"INSERT INTO reactions ({_REACTION_COLS}) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                   many=rows)

    def histogram(self, room_id, bin_s):
        rows = self._exec("SELECT offset_ms / (%s * 1000) AS b, count(*) AS n FROM reactions "
                          "WHERE room_id=%s GROUP BY b ORDER BY b", (bin_s, room_id), fetch="all")
        return [(int(r["b"]), int(r["n"])) for r in rows]

    def kind_counts(self, room_id):
        rows = self._exec("SELECT kind, count(*) AS n FROM reactions WHERE room_id=%s GROUP BY kind",
                          (room_id,), fetch="all")
        return {r["kind"]: int(r["n"]) for r in rows}

    def add_clip(self, room_id, user_id, start_s, end_s, label):
        return self._exec("INSERT INTO clips (room_id,user_id,start_s,end_s,label) VALUES (%s,%s,%s,%s,%s) "
                          "RETURNING id, room_id, user_id, start_s, end_s, label",
                          (room_id, user_id, start_s, end_s, label), fetch="one")

    def list_clips(self, room_id):
        return self._exec("SELECT id, room_id, user_id, start_s, end_s, label FROM clips WHERE room_id=%s ORDER BY id",
                          (room_id,), fetch="all")

    def has_cohort(self, scenario):
        r = self._exec("SELECT 1 AS x FROM exposures WHERE scenario=%s LIMIT 1", (scenario,), fetch="one")
        return r is not None

    def load_cohort(self, scenario, rows):
        self._exec("INSERT INTO exposures VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                   many=[(scenario, *r) for r in rows])

    def cohort_counts(self, scenario):
        rows = self._exec(
            "SELECT variant, count(*) AS n, count(*) FILTER (WHERE joined_d1) AS joined_d1, "
            "count(*) FILTER (WHERE returned_w2) AS returned_w2 FROM exposures WHERE scenario=%s GROUP BY variant",
            (scenario,), fetch="all")
        return {r["variant"]: {"n": int(r["n"]), "joined_d1": int(r["joined_d1"]),
                               "returned_w2": int(r["returned_w2"])} for r in rows}


def make_store(dsn: str | None = None) -> Store:
    if dsn:
        return PgStore(dsn)
    return MemStore()


__all__ = ["MemStore", "PgStore", "Store", "make_store"]
