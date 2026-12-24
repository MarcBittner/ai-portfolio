"""Eight stand-in company systems. They fail the way real ones do: a caller that times out is told nothing more."""
from __future__ import annotations

from .calendar import add_days
from .world import Record, World

NAMES = {"people": "People records", "budget": "Finance budget", "payroll": "Payroll", "account": "Account",
         "access": "App access", "laptop": "Laptop supplier", "loaner": "Loaner shelf", "orientation": "First-week calendar"}
PREFIX = {"people": "PR", "budget": "FB", "payroll": "PY", "account": "AC", "access": "AP", "laptop": "LT", "loaner": "LN",
          "orientation": "OR"}
SHIPS_AFTER, ARRIVES_AFTER = 3, 7


class NoAnswer(Exception):
    pass


class Refused(Exception):
    pass


def _call(w: World, system: str, work):
    fault = w.faults.get(system)
    if fault == "down":
        raise NoAnswer
    if fault:
        del w.faults[system]
    if fault == "refuse":
        raise Refused
    if fault == "lost_request":
        raise NoAnswer
    result = work()
    if fault == "lost_answer":
        raise NoAnswer
    return result


def create(w: World, system: str, ref: str, payload: dict[str, str]) -> Record:
    def work():
        n = sum(r.system == system for r in w.records) + 1
        w.records.append(Record(id=f"{PREFIX[system]}-{100 + n}", system=system, ref=ref, payload=payload, created=w.today))
        return w.records[-1]
    return _call(w, system, work)


def update(w: World, record: Record, payload: dict[str, str]) -> None:
    _call(w, record.system, lambda: record.payload.update(payload))


def cancel(w: World, record: Record) -> None:
    _call(w, record.system, lambda: setattr(record, "state", "cancelled"))


def find(w: World, system: str, ref: str) -> list[Record]:
    """Ask a system what it holds for our reference. A look-up changes nothing, so it only fails when the system is down."""
    if w.faults.get(system) == "down":
        raise NoAnswer
    return [r for r in w.records if r.system == system and r.ref == ref and r.state == "live"]


def laptop_state(w: World, r: Record) -> str:
    if r.state == "cancelled":
        return "cancelled"
    if w.today >= add_days(r.created, ARRIVES_AFTER):
        return "delivered"
    return "shipped" if w.today >= add_days(r.created, SHIPS_AFTER) else "ordered"
