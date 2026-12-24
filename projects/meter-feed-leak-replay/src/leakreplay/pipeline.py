"""From raw meter messages to litres over time, two ways: rebuilt, and the way a simple feed reads them."""

import csv
import io
import itertools
import sqlite3
import statistics
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

HEADER = ["meter_id", "device_serial", "ts", "counter"]
MAX_ROWS = 40_000
MAX_METERS = 20
MAX_SERIALS = 60
MAX_DAYS = 62
REGISTER = 65_536
SCHEMA = (Path(__file__).parent / "schema.sql").read_text()


@dataclass
class Row:
    line: int
    meter_id: str
    serial: str
    ts: int
    counter: int


@dataclass
class Parsed:
    rows: list
    rejects: list


@dataclass
class Interval:
    start: int
    end: int
    litres: float
    kind: str = "ok"

    @property
    def lpm(self) -> float:
        return self.litres * 60 / (self.end - self.start)


@dataclass
class Rebuilt:
    intervals: dict = field(default_factory=dict)
    held: list = field(default_factory=list)
    fates: dict = field(default_factory=dict)  # (meter, serial, ts) -> what happened to that reading
    duplicates: int = 0
    conflicts: int = 0
    spikes: int = 0
    out_of_order: int = 0


def epoch(text: str) -> int:
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("ts is not an ISO 8601 time") from None
    if moment.tzinfo is None:
        raise ValueError("ts has no time zone offset, so the hour is ambiguous")
    if not 2000 <= moment.year <= 2100:
        raise ValueError("ts is outside the years 2000 to 2100")
    return int(moment.timestamp())


def parse(text: str) -> Parsed:
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    try:
        header = [cell.strip().lower() for cell in next(reader, [])]
        if header != HEADER:
            raise ValueError("the first line must be: " + ",".join(HEADER))
        rows, rejects, meters, serials = [], [], set(), set()
        for cells in reader:
            if not cells:
                continue
            if len(rows) + len(rejects) >= MAX_ROWS:
                raise ValueError(f"more than {MAX_ROWS} rows; send a shorter period")
            line = reader.line_num
            try:
                if len(cells) != 4:
                    raise ValueError("expected 4 fields")
                meter, serial, ts, counter = (cell.strip() for cell in cells)
                if not meter or not serial or len(meter) > 40 or len(serial) > 40:
                    raise ValueError("meter_id and device_serial need 1 to 40 characters")
                if not (counter.isascii() and counter.isdigit() and len(counter) <= 5 and int(counter) < REGISTER):
                    raise ValueError(f"counter must be a whole number from 0 to {REGISTER - 1}")
                rows.append(Row(line, meter, serial, epoch(ts), int(counter)))
                meters.add(meter)
                serials.add((meter, serial))
            except ValueError as error:
                rejects.append({"line": line, "reason": str(error)})
            if len(meters) > MAX_METERS:
                raise ValueError(f"more than {MAX_METERS} meters")
            if len(serials) > MAX_SERIALS:
                raise ValueError(f"more than {MAX_SERIALS} device serials")
    except csv.Error as error:
        raise ValueError(f"not readable as CSV: {error}") from None
    if rows and max(r.ts for r in rows) - min(r.ts for r in rows) > MAX_DAYS * 86400:
        raise ValueError(f"readings span more than {MAX_DAYS} days; send a shorter period")
    return Parsed(rows, rejects)


def cadences(rows: list) -> dict:
    """The usual seconds between readings of each meter: the median step, so that one long silence, a quick
    repeat or another meter's schedule cannot define it."""
    stamps: dict = {}
    for row in rows:
        stamps.setdefault(row.meter_id, set()).add(row.ts)
    return {
        meter: statistics.median_low([b - a for a, b in itertools.pairwise(sorted(times))]) if len(times) > 1 else 300
        for meter, times in stamps.items()
    }


def rebuild(parsed: Parsed, devices: list) -> Rebuilt:
    db = sqlite3.connect(":memory:")
    try:
        db.executescript(SCHEMA)
        db.executemany(
            "INSERT INTO raw_reading VALUES (?, ?, ?, ?, ?)",
            [(r.line, r.meter_id, r.serial, r.ts, r.counter) for r in parsed.rows],
        )
        db.executemany(
            "INSERT INTO device VALUES (:meter_id, :serial, :litres_per_pulse)",
            devices,
        )
        result = Rebuilt()

        def one(sql):
            return db.execute(sql).fetchone()[0]

        result.out_of_order = one("SELECT COUNT(*) FROM late_arrival")
        result.duplicates = one("SELECT COALESCE(SUM(copies - 1), 0) FROM keyed WHERE variants = 1")
        result.conflicts = one("SELECT COALESCE(SUM(copies), 0) FROM keyed WHERE variants > 1")
        result.spikes = one("SELECT COUNT(*) FROM judged WHERE spike")
        for meter, serial, ts in db.execute("SELECT meter_id, serial, ts FROM keyed WHERE variants > 1"):
            result.fates[meter, serial, ts] = "quarantined: two values for one instant"
        for meter, serial, ts in db.execute("SELECT meter_id, serial, ts FROM judged WHERE spike"):
            result.fates[meter, serial, ts] = "dropped: single bad sample"
        unknown = "FROM keyed k WHERE NOT EXISTS (SELECT 1 FROM device d WHERE d.meter_id = k.meter_id" \
                  " AND d.serial = k.serial)"
        for meter, serial, since, count in db.execute(
            f"SELECT meter_id, serial, MIN(ts), SUM(copies) {unknown} GROUP BY meter_id, serial ORDER BY 1, 3"
        ):
            result.held.append({"meter_id": meter, "serial": serial, "since": since, "rows": count})
        for meter, serial, ts in db.execute(f"SELECT meter_id, serial, ts {unknown}"):
            result.fates[meter, serial, ts] = "held: serial not registered"
        usual = cadences(parsed.rows)
        for meter, serial, start, end, litres, kind in db.execute("SELECT * FROM step ORDER BY meter_id, finish"):
            if end - start > 2 * usual[meter] and kind == "ok":
                kind = "gap"
            result.intervals.setdefault(meter, []).append(Interval(start, end, litres, kind))
            result.fates[meter, serial, end] = {
                "ok": "counted",
                "gap": "counted: catch-up spread over the gap",
                "reset": "counted: device rebooted, only pulses since then",
                "rollover": "counted: register rolled over",
            }[kind]
        return result
    finally:
        db.close()


def naive(parsed: Parsed, devices: list) -> dict:
    """A common shortcut: sort by time, difference the counter, call any drop a rollover, give the whole
    difference to one reporting slot, and use the pulse factor of the earliest registered serial."""
    known = {(d["meter_id"], d["serial"]): d["litres_per_pulse"] for d in devices}
    ordered = sorted(parsed.rows, key=lambda r: (r.meter_id, r.ts, r.line))
    factor: dict = {}
    for row in ordered:
        if (row.meter_id, row.serial) in known:
            factor.setdefault(row.meter_id, known[row.meter_id, row.serial])
    slots = cadences(parsed.rows)
    last: dict = {}
    out: dict = {}
    for row in ordered:
        before = last.get(row.meter_id)
        last[row.meter_id] = row
        if before is None or row.meter_id not in factor or row.ts == before.ts:
            continue
        pulses = (row.counter - before.counter) % REGISTER
        slot = slots[row.meter_id]
        # Real clocks drift by seconds. Only a real silence is squeezed into one slot.
        start = before.ts if row.ts - before.ts <= 2 * slot else row.ts - slot
        out.setdefault(row.meter_id, []).append(Interval(start, row.ts, pulses * factor[row.meter_id]))
    return out
