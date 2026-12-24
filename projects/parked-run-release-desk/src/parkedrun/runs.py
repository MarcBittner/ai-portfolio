"""Reads the open runs: what `export_runs.py` collects from the Step Functions API."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from .plan import BadInput
from .walk import Definition, parse_definition

SERVICE_LIMIT = timedelta(days=365)
MAX_RUNS = 2000


@dataclass
class Run:
    arn: str
    name: str
    machine: str
    started: datetime
    state: str
    data: object
    definition: Definition | str  # a text says why it cannot be read
    ends: datetime | None  # the latest moment it can still be open
    older: bool
    problem: str = ""


def moment(text, what):
    try:
        found = datetime.fromisoformat(str(text))
    except ValueError as error:
        raise BadInput(f"{what}: {str(text)[:40]!r} is not a date and time like 2026-12-17T18:00:00Z") from error
    return found.astimezone(UTC) if found.tzinfo else found.replace(tzinfo=UTC)


def stamp(when):
    return when.strftime("%Y-%m-%dT%H:%M:%SZ") if when else None


def parked_at(events):
    """The state a run sits in: entered, and not left again."""
    open_states = []
    for event in sorted(events, key=lambda e: e.get("id", 0)):
        kind = event.get("type", "")
        if kind.endswith("StateEntered"):
            open_states.append(event["stateEnteredEventDetails"])
        elif kind.endswith("StateExited"):
            name = event.get("stateExitedEventDetails", {}).get("name")
            for at in range(len(open_states) - 1, -1, -1):
                if open_states[at]["name"] == name:
                    del open_states[at]
                    break
    return open_states


def read_runs(document, before):
    if not isinstance(document, dict) or not isinstance(document.get("executions"), list):
        raise BadInput('runs: expected {"exportedAt": ..., "executions": [...]}, as export_runs.py writes it')
    if len(document["executions"]) > MAX_RUNS:
        raise BadInput(f"runs: at most {MAX_RUNS} open runs at once")
    definitions, seen, found = document.get("definitions") or {}, {}, []
    for number, item in enumerate(document["executions"], 1):
        try:
            if item.get("status", "RUNNING") != "RUNNING":
                continue
            found.append(_run(item, definitions, seen, before))
        except (KeyError, TypeError, AttributeError) as error:
            raise BadInput(f"runs: execution {number} cannot be read ({error})") from error
    return moment(document.get("exportedAt"), "runs: exportedAt"), found


def _run(item, definitions, seen, before):
    machine = item["stateMachineArn"].rsplit(":", 1)[-1]
    known = before.machines.get(machine)
    if known is None:
        raise BadInput(f"runs: {item['name']} belongs to state machine {machine}, which is not in the plan")
    key = item.get("definitionKey")
    if key is not None and key not in definitions:
        raise BadInput(f"runs: {item['name']} names definition {key}, which is not in the file")
    if (machine, key) not in seen:
        text = known.definition if key is None else definitions[key]
        seen[machine, key] = parse_definition(text, machine, known.role), key is not None and _differs(text, known)
    definition, older = seen[machine, key]
    started = moment(item["startDate"], f"runs: startDate of {item['name']}")
    run = Run(item["executionArn"], item["name"], machine, started, "", None, definition, None, older)
    if isinstance(definition, str):
        run.problem = definition
        run.ends = started + SERVICE_LIMIT
        return run
    if definition.limit:
        run.ends = started + timedelta(seconds=min(definition.limit, 366 * 86400))
    at = parked_at(item.get("events") or [])
    outer = [s for s in at if definition.states.get(s["name"], {}).get("Type") not in ("Parallel", "Map")]
    if not at:
        run.problem = "its history does not show which state it is in"
    elif len(at) > 1 or outer[:1] != at[:1] or at[0]["name"] not in definition.states:
        run.state = at[0]["name"]
        run.problem = "it is parked inside a Parallel or Map state, which has to be read by hand"
    else:
        run.state = at[0]["name"]
        text = at[0].get("input")
        try:
            run.data = json.loads(text)
        except (TypeError, ValueError):
            run.problem = "its history was exported without the input of its state"
    return run


def _differs(text, known):
    try:
        return json.loads(text) != json.loads(known.definition)
    except (TypeError, ValueError):
        return True
