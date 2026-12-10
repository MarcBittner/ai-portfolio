"""Normalise both feeds into one event list and report what the ingestion saw."""
from __future__ import annotations

from datetime import date, datetime

from demurrage_audit import data

TERMINAL_CODES = {"AVL": "available", "OGF": "gate_out", "IGE": "empty_return",
                  "CUS-H": "hold_on", "CUS-R": "hold_off", "CLOSED": "closed", "NOAPPT": "no_appointment"}
CARRIER_NAMES = {"Available for pickup": "available", "Full out": "gate_out",
                 "Empty returned": "empty_return", "Customs hold": "hold_on", "Hold released": "hold_off"}
SINGLE = ("available", "gate_out", "empty_return")


def ingest(terminal=None, carrier=None) -> dict:
    terminal = data.TERMINAL_FEED if terminal is None else terminal
    carrier = data.CARRIER_FEED if carrier is None else carrier
    rows = [("terminal", c, TERMINAL_CODES.get(code), code, datetime.fromisoformat(ts).date())
            for c, code, ts in terminal]
    rows += [("carrier", c, CARRIER_NAMES.get(name), name, datetime.strptime(d, "%m/%d/%Y").date())
             for c, name, d in carrier]
    events: dict[tuple[str, str, date], set[str]] = {}
    unmapped, repeats = [], 0
    for source, cntr, kind, raw, day in rows:
        if kind is None:
            unmapped.append({"source": source, "container": cntr, "code": raw})
            continue
        key = (cntr, kind, day)
        if source in events.get(key, set()):
            repeats += 1
        events.setdefault(key, set()).add(source)
    dates: dict[tuple[str, str], set[date]] = {}
    for cntr, kind, day in events:
        if kind in SINGLE:
            dates.setdefault((cntr, kind), set()).add(day)
    conflicts = [{"container": c, "event": k, "dates": sorted(d.isoformat() for d in ds)}
                 for (c, k), ds in sorted(dates.items()) if len(ds) > 1]
    health = {"terminal_rows": len(terminal), "carrier_rows": len(carrier), "repeats_dropped": repeats,
              "confirmed_by_both": sum(len(s) == 2 for s in events.values()),
              "unmapped": unmapped, "conflicts": conflicts}
    return {"events": events, "health": health}
