"""The one shape every connector produces, and the contract a connector has to meet."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

ACTIONS = {"signin", "mfa_push", "process", "api_call", "file_download"}
OUTCOMES = {"success", "denied"}


@dataclass(frozen=True)
class Event:
    id: str
    ts: int
    source: str
    action: str
    outcome: str
    user: str
    ip: str = ""
    host: str = ""
    target: str = ""


@dataclass(frozen=True)
class Connector:
    name: str
    title: str
    category: str
    answers: str
    parse: Callable[[dict], Event]
    sample: Callable[[], list[dict]]


def epoch(iso: str) -> int:
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(UTC).timestamp())


def contract_error(ev: Event) -> str:
    if not ev.id:
        return "no record id, so a retry would duplicate it"
    if not ev.user:
        return "no user"
    if ev.action not in ACTIONS:
        return f"unknown action {ev.action!r}"
    if ev.outcome not in OUTCOMES:
        return f"unknown outcome {ev.outcome!r}"
    if ev.ts <= 0:
        return "bad timestamp"
    return ""


def ingest(connector: Connector, records: list[dict]) -> tuple[list[Event], list[dict]]:
    good, bad = [], []
    for raw in records:
        try:
            ev = connector.parse(raw)
            why = contract_error(ev)
        except KeyError as exc:
            ev, why = None, f"field {exc.args[0]!r} is missing"
        except (TypeError, ValueError, AttributeError) as exc:
            ev, why = None, f"could not read the record ({type(exc).__name__})"
        if why:
            bad.append({"why": why, "record": raw})
        else:
            good.append(ev)
    return good, bad
