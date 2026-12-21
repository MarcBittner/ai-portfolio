"""Append-only event log. Each row's hash covers the previous hash, so editing or removing a row breaks every later one."""
import hashlib
import json
import sqlite3
import threading
import time

GENESIS = "0" * 64


def row_hash(prev: str, session: str, seq: int, ts: float, role: str, device: str, kind: str, payload: dict, outcome: str) -> str:
    doc = json.dumps([prev, session, seq, ts, role, device, kind, payload, outcome], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(doc.encode()).hexdigest()


class Audit:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.db.execute(
            "create table if not exists ev (session text, seq integer, ts real, role text, device text, kind text,"
            " payload text, outcome text, prev text, hash text, primary key (session, seq))"
        )

    def append(self, session: str, role: str, device: str, kind: str, payload: dict, outcome: str = "ok", ts: float | None = None) -> dict:
        with self.lock:
            last = self.db.execute("select seq, hash from ev where session=? order by seq desc limit 1", (session,)).fetchone()
            seq, prev = (last[0] + 1, last[1]) if last else (1, GENESIS)
            ts = round(ts if ts is not None else time.time(), 3)
            h = row_hash(prev, session, seq, ts, role, device, kind, payload, outcome)
            self.db.execute(
                "insert into ev values (?,?,?,?,?,?,?,?,?,?)",
                (session, seq, ts, role, device, kind, json.dumps(payload, sort_keys=True), outcome, prev, h),
            )
            self.db.commit()
        return {"seq": seq, "ts": ts, "role": role, "device": device, "kind": kind, "payload": payload, "outcome": outcome, "hash": h}

    def events(self, session: str, since: int = 0) -> list[dict]:
        cur = self.db.execute(
            "select seq, ts, role, device, kind, payload, outcome, prev, hash from ev where session=? and seq>? order by seq", (session, since)
        )
        return [
            {"seq": s, "ts": t, "role": r, "device": d, "kind": k, "payload": json.loads(p), "outcome": o, "prev": pv, "hash": h}
            for s, t, r, d, k, p, o, pv, h in cur
        ]

    def verify(self, session: str) -> dict:
        prev = GENESIS
        rows = self.events(session)
        for e in rows:
            want = row_hash(prev, session, e["seq"], e["ts"], e["role"], e["device"], e["kind"], e["payload"], e["outcome"])
            if e["prev"] != prev or e["hash"] != want:
                return {"ok": False, "events": len(rows), "first_bad_seq": e["seq"]}
            prev = e["hash"]
        return {"ok": True, "events": len(rows), "head": prev}

    def tamper(self, session: str, seq: int) -> bool:
        """Demo only: rewrites one stored payload without re-hashing, as an attacker with database access would."""
        with self.lock:
            cur = self.db.execute("update ev set payload=? where session=? and seq=?", ('{"edited":true}', session, seq))
            self.db.commit()
            return cur.rowcount == 1
