"""Append-only, hash-chained custody ledger. Ownership, location and intake status are never
stored: they are projections folded from the events that have not been reversed."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from typing import Any

from . import data

GENESIS = "0" * 64
BASE_TS = 1_793_610_000
STEP = 420

SCHEMA = """
CREATE TABLE events (
  seq INTEGER PRIMARY KEY, subject TEXT NOT NULL, type TEXT NOT NULL, actor TEXT NOT NULL,
  role TEXT NOT NULL, account TEXT, payload TEXT NOT NULL, reverses INTEGER, ts INTEGER NOT NULL,
  prev_hash TEXT NOT NULL, hash TEXT NOT NULL UNIQUE);
CREATE UNIQUE INDEX one_reversal ON events(reverses) WHERE reverses IS NOT NULL;
CREATE TRIGGER no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'ledger is append-only'); END;
CREATE TRIGGER no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'ledger is append-only'); END;
"""

COLS = "seq,subject,type,actor,role,account,payload,reverses,ts,prev_hash,hash"


class LedgerError(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status, self.msg = status, msg


def digest(e: dict[str, Any]) -> str:
    body = {k: e[k] for k in ("seq", "subject", "type", "actor", "role", "account", "payload",
                              "reverses", "ts", "prev_hash")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    prev = GENESIS
    for e in rows:
        if e["prev_hash"] != prev or digest(e) != e["hash"]:
            return {"ok": False, "events": len(rows), "bad_seq": e["seq"], "head": prev}
        prev = e["hash"]
    return {"ok": True, "events": len(rows), "bad_seq": None, "head": prev}


def _row(r: tuple) -> dict[str, Any]:
    e = dict(zip(COLS.split(","), r, strict=True))
    e["payload"] = json.loads(e["payload"])
    return e


def touch(e: dict[str, Any]) -> set[str]:
    return {e["subject"], e["payload"].get("asset_id")} - {None}


class Vault:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.lock = threading.RLock()
        self.intakes: dict[str, dict[str, Any]] = {}
        self.reviews: dict[str, dict[str, Any]] = {}
        self.idem: dict[str, str] = {}
        self.next_intake = 107
        self.last_webhook: tuple[bytes, str] | None = None

    def rows(self) -> list[dict[str, Any]]:
        cur = self.db.execute(f"SELECT {COLS} FROM events ORDER BY seq")
        return [_row(r) for r in cur.fetchall()]

    def append(self, subject: str, etype: str, actor: str, role: str, account: str | None,
               payload: dict[str, Any], reverses: int | None = None) -> dict[str, Any]:
        with self.lock:
            last = self.db.execute("SELECT seq, hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            seq, prev = (last[0] + 1, last[1]) if last else (1, GENESIS)
            e = {"seq": seq, "subject": subject, "type": etype, "actor": actor, "role": role,
                 "account": account, "payload": payload, "reverses": reverses,
                 "ts": BASE_TS + seq * STEP, "prev_hash": prev}
            e["hash"] = digest(e)
            self.db.execute(
                f"INSERT INTO events ({COLS}) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (e["seq"], e["subject"], e["type"], e["actor"], e["role"], e["account"],
                 json.dumps(payload, sort_keys=True), reverses, e["ts"], prev, e["hash"]))
            self.db.commit()
            return e

    def active(self) -> list[dict[str, Any]]:
        rows = self.rows()
        gone = {e["reverses"] for e in rows if e["type"] == "REVERSAL"}
        return [e for e in rows if e["type"] != "REVERSAL" and e["seq"] not in gone]

    def project(self) -> dict[str, Any]:
        intakes: dict[str, dict[str, Any]] = {}
        assets: dict[str, dict[str, Any]] = {}
        for e in self.active():
            p, t, s = e["payload"], e["type"], e["subject"]
            if t == "INTAKE_RECEIVED":
                intakes[s] = {**p["intake"], "status": "received", "asset_id": None}
            elif t == "INTAKE_HELD":
                intakes[s]["status"] = "held"
            elif t == "INTAKE_RELEASED":
                intakes[s]["status"] = "received"
            elif t == "INTAKE_REJECTED":
                intakes[s]["status"] = "rejected"
            elif t == "INTAKE_ACCEPTED":
                i = intakes[s]
                i["status"], i["asset_id"] = "accepted", p["asset_id"]
                assets[p["asset_id"]] = {
                    "id": p["asset_id"], "intake_id": s, "account": i["account"], "sku": i["sku"],
                    "serial": i["serial"], "weight_g": i["weight_g"], "value_usd": i["value_usd"],
                    "location": p["location"], "status": "stored"}
            elif t == "TRANSFERRED":
                assets[s]["account"] = p["to"]
            elif t == "SHIP_REQUESTED":
                assets[s]["status"], assets[s]["destination"] = "ship_requested", p["destination"]
            elif t == "SHIPPED":
                assets[s]["status"], assets[s]["location"] = "shipped", "in transit"
        return {"intakes": intakes, "assets": assets}

    def reverse(self, seq: int, actor: str, role: str, account: str | None, reason: str) -> dict[str, Any]:
        with self.lock:
            act = self.active()
            target = next((e for e in act if e["seq"] == seq), None)
            if target is None:
                raise LedgerError(404, "event not found, or already reversed")
            later = [e for e in act if e["seq"] > seq and touch(e) & touch(target)]
            if later:
                raise LedgerError(409, f"event {later[-1]['seq']} ({later[-1]['type']}) depends on it; "
                                       "undo that one first")
            return self.append(target["subject"], "REVERSAL", actor, role, account,
                               {"reason": reason, "of_type": target["type"]}, reverses=seq)

    def latest_active(self, subject: str, asset_id: str | None = None) -> dict[str, Any] | None:
        keys = {subject, asset_id} - {None}
        mine = [e for e in self.active() if touch(e) & keys]
        return mine[-1] if mine else None

    def tamper_check(self) -> dict[str, Any]:
        """Verify a copy whose append-only triggers were dropped and one payload edited."""
        with self.lock:
            copy = sqlite3.connect(":memory:")
            self.db.backup(copy)
        copy.execute("DROP TRIGGER no_update")
        row = copy.execute("SELECT seq, payload FROM events WHERE type='INTAKE_ACCEPTED' "
                           "ORDER BY seq DESC LIMIT 1").fetchone()
        if row is None:
            raise LedgerError(409, "nothing to tamper with yet")
        body = json.loads(row[1])
        body["location"] = "Z-99"
        copy.execute("UPDATE events SET payload=? WHERE seq=?", (json.dumps(body, sort_keys=True), row[0]))
        rows = [_row(r) for r in copy.execute(f"SELECT {COLS} FROM events ORDER BY seq")]
        copy.close()
        return {"edited_seq": row[0], "edit": "stored location changed to Z-99",
                "result": verify_rows(rows)}


def seeded() -> Vault:
    v = Vault()
    for n, (acct, sku, serial, w, fin, loc) in enumerate(data.SEED_STOCK, 1):
        iid = f"IN-{n:03d}"
        intake = {"id": iid, "account": acct, "sku": sku, "serial": serial, "weight_g": w,
                  "fineness": fin, "value_usd": _value(sku, w, fin), "grade": 10 if sku == "card-graded" else None,
                  "note": f"{data.SPECS[sku]['name']}, serial {serial}. Original paperwork present.",
                  "partner": "meridian"}
        v.append(iid, "INTAKE_RECEIVED", "partner:meridian", "partner", None, {"intake": intake})
        v.append(iid, "INTAKE_ACCEPTED", "ops:maya", "ops", None,
                 {"asset_id": f"AS-{n:03d}", "location": loc, "seed": True})
    for i in data.INTAKES:
        intake = {**i, "partner": "meridian"}
        v.append(i["id"], "INTAKE_RECEIVED", "partner:meridian", "partner", None, {"intake": intake})
    return v


def _value(sku: str, w: float, fin: float | None) -> int:
    if fin:
        return round(w * fin * data.PRICE_PER_G_GOLD, -2)
    lo, hi = data.SPECS[sku]["value_range"]
    return int((lo + hi) / 2 // 100 * 100)
