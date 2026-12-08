"""Append-only bitemporal store on SQLite: valid_date = event time, known_at = knowledge time."""

import hashlib
import json
import sqlite3
from datetime import UTC, datetime

from btlake import data

PRICE_ALIASES = {"close": "close", "px_last": "close", "last_px": "close", "c": "close"}

SCHEMA = """
CREATE TABLE securities(sec_id TEXT PRIMARY KEY, name TEXT, dataset TEXT, listed_from TEXT);
CREATE TABLE identifiers(sec_id TEXT, id_type TEXT, id_value TEXT, valid_from TEXT, valid_to TEXT);
CREATE TABLE corp_actions(sec_id TEXT, kind TEXT, effective TEXT, ratio REAL, known_at TEXT);
CREATE TABLE batches(batch_id TEXT PRIMARY KEY, vendor TEXT, received_at TEXT, format TEXT,
  status TEXT, note TEXT, n_rows INT, n_new INT, n_dup INT, n_revised INT, n_late INT, n_rejected INT);
CREATE TABLE facts(sec_id TEXT, field TEXT, valid_date TEXT, value REAL, known_at TEXT,
  vendor TEXT, batch_id TEXT, flag TEXT);
CREATE INDEX facts_k ON facts(sec_id, field, valid_date, known_at);
"""

ASOF = """
SELECT sec_id, valid_date, value, known_at, vendor, batch_id, flag FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY sec_id, field, valid_date
                               ORDER BY known_at DESC, rowid DESC) AS rn
  FROM facts WHERE field = 'close' AND known_at <= :k {extra})
WHERE rn = 1 ORDER BY sec_id, valid_date
"""

LATEST = "9999-12-31T23:59:59Z"


def _iso_from_us(d: str) -> str:
    m, dd, y = d.split("/")
    return f"{y}-{m}-{dd}"


def _iso_from_ms(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=UTC).date().isoformat()


def normalize(batch: dict, cusip_to_sec: dict, figi_to_sec: dict, ticker_to_sec: dict):
    """Vendor rows -> (sec_id, valid_date, value) plus problems. Never raises on a bad row."""
    good, rejected, unknown = [], [], set()
    for r in batch["rows"]:
        try:
            if batch["vendor"] == "A":
                sec, vd, raw = ticker_to_sec[r["symbol"]], r["trade_date"], r["close"]
            elif batch["vendor"] == "B":
                sec, vd = cusip_to_sec[r["cusip"]], _iso_from_us(r["date"])
                col = next((k for k in r if PRICE_ALIASES.get(k) == "close"), None)
                if col is None:
                    unknown |= {k for k in r if k not in ("cusip", "date")}
                    continue
                raw = r[col]
            else:
                sec, vd, raw = figi_to_sec[r["figi"]], _iso_from_ms(r["epoch_ms"]), r["c"]
            val = float(raw)
        except (KeyError, ValueError, TypeError) as e:
            rejected.append((r, f"unparseable row: {e!r}"))
            continue
        if val <= 0:
            rejected.append((r, f"non-positive price {val}"))
            continue
        good.append((sec, vd, val))
    return good, rejected, unknown


class Lake:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.log: list[dict] = []
        self.renamed_seen = False
        self._seed()
        for b in data.feeds():
            self.ingest(b)

    def _seed(self) -> None:
        q = self.db.execute
        for s in data.SECURITIES:
            q("INSERT INTO securities VALUES(?,?,?,?)",
              (s["sec_id"], s["name"], data.DATASETS[s["vendor"]]["name"], data.START.isoformat()))
            q("INSERT INTO identifiers VALUES(?,?,?,?,?)", (s["sec_id"], "cusip", s["id"], "0000-00-00", None))
            if s["sec_id"] in data.FIGI:
                q("INSERT INTO identifiers VALUES(?,?,?,?,?)",
                  (s["sec_id"], "figi", data.FIGI[s["sec_id"]], "0000-00-00", None))
            q("INSERT INTO identifiers VALUES(?,?,?,?,?)", (s["sec_id"], "ticker", s["ticker"], "0000-00-00", None))
        for c in data.IDENT_CHANGES:
            q("UPDATE identifiers SET valid_to=? WHERE sec_id=? AND id_type='ticker' AND id_value=?",
              (c["effective"], c["sec_id"], c["old"]))
            q("INSERT INTO identifiers VALUES(?,?,?,?,?)", (c["sec_id"], "ticker", c["new"], c["effective"], None))
        for a in data.CORP_ACTIONS:
            q("INSERT INTO corp_actions VALUES(?,?,?,?,?)",
              (a["sec_id"], a["kind"], a["effective"], a["ratio"], a["known_at"]))

    def _map(self, id_type: str) -> dict:
        return {v: s for s, v in self.db.execute(
            "SELECT sec_id, id_value FROM identifiers WHERE id_type=?", (id_type,))}

    def ingest(self, batch: dict) -> dict:
        """Idempotent: an identical (key, value) is skipped, a new value is stored as a revision."""
        rec = {"batch_id": batch["batch_id"], "vendor": batch["vendor"], "received_at": batch["received_at"],
               "format": batch["format"], "status": "loaded", "note": "", "n_rows": len(batch["rows"]),
               "n_new": 0, "n_dup": 0, "n_revised": 0, "n_late": 0, "n_rejected": 0}
        if "error" in batch or not batch["rows"]:
            rec.update(status="failed", note=batch.get("error", "empty payload"))
        else:
            good, rejected, unknown = normalize(batch, self._map("cusip"), self._map("figi"), self._map("ticker"))
            if unknown and not good:
                rec.update(status="quarantined", n_rejected=len(batch["rows"]),
                           note="schema drift: no mapped price column; unmapped: " + ", ".join(sorted(unknown)))
            else:
                recv_day = batch["received_at"][:10]
                for sec, vd, val in good:
                    cur = self.db.execute(
                        "SELECT value FROM facts WHERE sec_id=? AND field='close' AND valid_date=? "
                        "AND known_at<=? ORDER BY known_at DESC, rowid DESC LIMIT 1",
                        (sec, vd, batch["received_at"])).fetchone()
                    if cur and cur[0] == val:
                        rec["n_dup"] += 1
                        continue
                    flag = ""
                    if cur:
                        flag, rec["n_revised"] = "revision", rec["n_revised"] + 1
                    else:
                        rec["n_new"] += 1
                    if vd < recv_day:
                        flag = (flag + "+late").strip("+")
                        rec["n_late"] += 1
                    self.db.execute("INSERT INTO facts VALUES(?,?,?,?,?,?,?,?)",
                                    (sec, "close", vd, val, batch["received_at"], batch["vendor"],
                                     batch["batch_id"], flag))
                rec["n_rejected"] = len(rejected)
                notes = [f"{reason} ({r})" for r, reason in rejected]
                if batch["vendor"] == "B" and "last_px" in batch["rows"][0] and not self.renamed_seen:
                    self.renamed_seen = True
                    notes.append("column px_last renamed to last_px: mapped by alias table")
                rec["note"] = "; ".join(notes)
        self.db.execute("INSERT OR REPLACE INTO batches VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        tuple(rec[k] for k in ("batch_id", "vendor", "received_at", "format", "status", "note",
                                               "n_rows", "n_new", "n_dup", "n_revised", "n_late", "n_rejected")))
        self.log.append(rec)
        return rec

    def fact_count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM facts").fetchone()[0]

    def resolve(self, ident: str, on: str | None = None) -> tuple[str, str] | None:
        """Identifier (any type, any era) -> (sec_id, ticker in force on `on`)."""
        row = self.db.execute("SELECT sec_id FROM identifiers WHERE UPPER(id_value)=UPPER(?)", (ident,)).fetchone()
        if not row:
            return None
        sec = row[0]
        return sec, self.ticker_on(sec, on)

    def ticker_on(self, sec: str, on: str | None) -> str:
        on = on or "9999-12-31"
        r = self.db.execute(
            "SELECT id_value FROM identifiers WHERE sec_id=? AND id_type='ticker' AND valid_from<=? "
            "AND (valid_to IS NULL OR valid_to>?)", (sec, on, on)).fetchone()
        return r[0]

    def name(self, sec: str) -> str:
        return self.db.execute("SELECT name FROM securities WHERE sec_id=?", (sec,)).fetchone()[0]

    def dataset(self, sec: str) -> dict:
        n = self.db.execute("SELECT dataset FROM securities WHERE sec_id=?", (sec,)).fetchone()[0]
        return next(d for d in data.DATASETS.values() if d["name"] == n)

    def asof(self, known: str, sec: str | None = None, lo: str | None = None, hi: str | None = None) -> list[dict]:
        extra, args = "", {"k": known}
        if sec:
            extra += " AND sec_id=:s"
            args["s"] = sec
        if lo:
            extra += " AND valid_date>=:lo"
            args["lo"] = lo
        if hi:
            extra += " AND valid_date<=:hi"
            args["hi"] = hi
        cur = self.db.execute(ASOF.format(extra=extra), args)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur]

    def versions(self, sec: str, vd: str) -> list[dict]:
        cur = self.db.execute("SELECT value, known_at, vendor, batch_id, flag FROM facts WHERE sec_id=? "
                              "AND field='close' AND valid_date=? ORDER BY known_at, rowid", (sec, vd))
        return [dict(zip(("value", "known_at", "vendor", "batch_id", "flag"), r)) for r in cur]

    def split_factor(self, sec: str, vd: str, known: str, upto: str) -> float:
        """Product of split ratios effective after vd, up to `upto`, announced by `known`."""
        f = 1.0
        for ratio, in self.db.execute(
                "SELECT ratio FROM corp_actions WHERE sec_id=? AND kind='split' AND effective>? "
                "AND effective<=? AND known_at<=?", (sec, vd, upto, known)):
            f *= ratio
        return f

    def universe(self, on: str, known: str) -> list[str]:
        """Securities with a price on `on` (as known) that are not delisted by then."""
        out = []
        for s, in self.db.execute("SELECT sec_id FROM securities ORDER BY sec_id"):
            delisted = self.db.execute(
                "SELECT effective FROM corp_actions WHERE sec_id=? AND kind='delist' AND effective<=? "
                "AND known_at<=?", (s, on, known)).fetchone()
            if not delisted:
                out.append(s)
        return out

    def batch_log(self) -> list[dict]:
        cur = self.db.execute("SELECT * FROM batches ORDER BY batch_id")
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur]


def digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def eod(date_iso: str) -> str:
    return f"{date_iso}T22:00:00Z"
