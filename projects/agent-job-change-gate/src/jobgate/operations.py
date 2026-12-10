"""The whole write surface an agent can ask for. Anything not listed here does not exist."""

import re
from copy import deepcopy

from .scheduler import clock, hm

OPERATIONS = {
    "reschedule": {
        "description": "Change the earliest start time of a job.",
        "value": {"type": "string", "pattern": r"^([01]\d|2[0-3]):[0-5]\d$"},
    },
    "set_retries": {
        "description": "Set how many times a failed run is retried (0 to 5).",
        "value": {"type": "integer", "minimum": 0, "maximum": 5},
    },
    "add_dependency": {
        "description": "Make a job wait for another job.",
        "value": {"type": "string", "description": "id of the upstream job"},
    },
    "remove_dependency": {
        "description": "Stop a job waiting for another job.",
        "value": {"type": "string", "description": "id of the upstream job"},
    },
    "set_enabled": {
        "description": "Turn a job on or off.",
        "value": {"type": "boolean"},
    },
}


class Invalid(ValueError):
    pass


def validate(op: dict, jobs: dict) -> dict:
    if not isinstance(op, dict) or set(op) != {"op", "job", "value"}:
        raise Invalid("an operation has exactly the fields op, job and value")
    name, job, value = op["op"], op["job"], op["value"]
    if not isinstance(name, str) or name not in OPERATIONS:
        raise Invalid(f"unknown operation {name!r}")
    if not isinstance(job, str) or job not in jobs:
        raise Invalid(f"unknown job {job!r}")
    if name == "reschedule":
        ok = isinstance(value, str) and re.match(OPERATIONS[name]["value"]["pattern"], value)
    elif name == "set_retries":
        ok = type(value) is int and 0 <= value <= 5
    elif name == "set_enabled":
        ok = type(value) is bool
    else:
        ok = isinstance(value, str) and value in jobs
    if not ok:
        raise Invalid(f"bad value for {name}: {value!r}")
    return {"op": name, "job": job, "value": value}


def apply(ops: list[dict], jobs: dict) -> dict:
    new = deepcopy(jobs)
    for o in ops:
        job, value = new[o["job"]], o["value"]
        if o["op"] == "reschedule":
            job["start"] = hm(value)
        elif o["op"] == "set_retries":
            job["retries"] = value
        elif o["op"] == "set_enabled":
            job["enabled"] = value
        elif o["op"] == "add_dependency" and value not in job["after"]:
            job["after"].append(value)
        elif o["op"] == "remove_dependency" and value in job["after"]:
            job["after"].remove(value)
    return new


def describe(o: dict, jobs: dict) -> str:
    title, value = jobs[o["job"]]["title"], o["value"]
    if o["op"] == "reschedule":
        return f"{title}: start {clock(jobs[o['job']]['start'])} -> {value}"
    if o["op"] == "set_retries":
        return f"{title}: retries {jobs[o['job']]['retries']} -> {value}"
    if o["op"] == "set_enabled":
        return f"{title}: turn {'on' if value else 'off'}"
    verb = "wait for" if o["op"] == "add_dependency" else "stop waiting for"
    return f"{title}: {verb} {jobs[value]['title']}"
