"""SQLite twin of the PL/SQL, for hosts that cannot run Oracle. tests/test_parity.py holds the two equal."""

import re
import sqlite3
from datetime import date, datetime

from rar.scripts import AS_OF, statements

TRIGGER = """
CREATE TRIGGER assets_status_chk BEFORE UPDATE OF status ON assets
WHEN NOT EXISTS (SELECT 1 FROM allowed_moves WHERE from_status = OLD.status AND to_status = NEW.status)
BEGIN SELECT RAISE(ABORT, 'ILLEGAL_MOVE'); END;
CREATE TRIGGER assets_status_audit AFTER UPDATE OF status ON assets
BEGIN INSERT INTO asset_audit (serial_no, from_status, to_status, event_on)
VALUES (OLD.serial_no, OLD.status, NEW.status, NEW.status_on); END;
"""
CODES = {"1": "SHIPPED_IN", "2": "RECEIVED", "3": "IN_REPAIR", "4": "AWAITING_PARTS", "5": "REPAIRED"}


def _day(text, fmt, pattern):
    if not text or not re.fullmatch(pattern, text):
        return None
    try:
        return datetime.strptime(text, fmt).date().isoformat()
    except ValueError:
        return None


class LocalStore:
    engine = "SQLite twin of the PL/SQL"

    def __init__(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        for stmt in statements("01_schema.sql"):
            stmt = stmt.replace("NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY", "INTEGER PRIMARY KEY")
            self.db.execute(stmt)
        for stmt in statements("02_seed.sql"):
            self.db.execute(stmt)
        self.db.executescript(TRIGGER)
        self.db.commit()

    def rows(self, sql, *args):
        cur = self.db.execute(sql, args)
        names = [c[0].lower() for c in cur.description]
        return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]

    def convert(self):
        with self.db:
            for table in ("conv_errors", "asset_audit", "feed_log", "assets"):
                self.db.execute(f"DELETE FROM {table}")
            for r in self.rows("SELECT * FROM legacy_stage ORDER BY row_no"):
                serial = r["old_serial"].strip(" ").upper()
                vendor = r["vendor"].upper()
                status = CODES.get(r["stat_cd"])
                shipped = _day(r["ship_dt"], "%Y%m%d", r"\d{8}")
                reason = None
                if not self.rows("SELECT 1 FROM vendors WHERE vendor_code = ?", vendor):
                    reason = "UNKNOWN_VENDOR"
                elif status is None:
                    reason = "UNKNOWN_STATUS"
                elif shipped is None:
                    reason = "BAD_DATE"
                elif self.rows("SELECT 1 FROM assets WHERE serial_no = ?", serial):
                    reason = "DUPLICATE_SERIAL"
                if reason:
                    self.db.execute("INSERT INTO conv_errors VALUES (?, ?)", (r["row_no"], reason))
                else:
                    self.db.execute(
                        "INSERT INTO assets VALUES (?, ?, ?, ?, ?, ?)", (serial, r["part_no"], vendor, status, shipped, shipped)
                    )

    def apply_feed(self, line):
        msg, serial, status, when = (line.split("|") + ["", "", "", ""])[:4]
        day = _day(when, "%Y-%m-%d", r"\d{4}-\d{2}-\d{2}")
        with self.db:
            if not (msg and serial and status):
                result = "BAD_LINE"
            elif self.rows("SELECT 1 FROM feed_log WHERE msg_id = ? AND result = 'APPLIED'", msg):
                result = "DUPLICATE"
            elif day is None:
                result = "BAD_DATE"
            else:
                found = self.rows("SELECT status_on FROM assets WHERE serial_no = ?", serial)
                if not found:
                    result = "UNKNOWN_SERIAL"
                elif day < found[0]["status_on"]:
                    result = "OUT_OF_ORDER"
                else:
                    try:
                        self.db.execute("UPDATE assets SET status = ?, status_on = ? WHERE serial_no = ?", (status, day, serial))
                        result = "APPLIED"
                    except sqlite3.IntegrityError:
                        result = "ILLEGAL_MOVE"
            self.db.execute("INSERT INTO feed_log (msg_id, line, result) VALUES (?, ?, ?)", (msg[:30] or "-", line[:200] or "-", result))
        return result

    def overdue(self, as_of=AS_OF):
        out = []
        for r in self.rows(
            "SELECT a.serial_no, a.part_no, a.vendor_code, a.status, a.shipped_on, v.turnaround_days "
            "FROM assets a JOIN vendors v ON v.vendor_code = a.vendor_code WHERE a.status <> 'RETURNED'"
        ):
            days = (date.fromisoformat(as_of) - date.fromisoformat(r.pop("shipped_on"))).days
            over = days - r.pop("turnaround_days")
            if over > 0:
                out.append({**r, "days_out": days, "days_over": over})
        return sorted(out, key=lambda r: (-r["days_over"], r["serial_no"]))

    def snapshot(self):
        return {
            "assets": self.rows("SELECT serial_no, vendor_code, status, status_on FROM assets ORDER BY serial_no"),
            "rejected": self.rows("SELECT row_no, reason FROM conv_errors ORDER BY row_no"),
            "feed": self.rows("SELECT msg_id, result FROM feed_log ORDER BY log_id"),
            "audit": self.rows("SELECT serial_no, from_status, to_status, event_on FROM asset_audit ORDER BY audit_id"),
            "overdue": self.overdue(),
        }
