"""The sentences on the screen. Each one is built from the numbers of a check."""
from .data import FABS

DECISION = {"on": "Alarms on", "silent": "Silent run", "hold": "Hold"}
CHECK = {"same": "Same score as notebook", "back": "No step back", "proof": "Catch rate proven",
         "false": "False alarms", "run": "Fab can run it"}
MEANS = {"on": "The model raises alarms.",
         "silent": "The model scores each wafer but raises no alarm. Today's limits stay on.",
         "hold": "The model is not installed. Today's limits stay on."}
NAME = {f.id: f.name for f in FABS}
VERSION = {f.id: f.version for f in FABS}
LATEST = "8.3"


def count(n: float, noun: str) -> str:
    return f"{n:g} {noun}" if n == 1 else f"{n:g} {noun}s"


def work(kind: str, fab: str | None = None) -> str:
    return {"window": "Fix which readings the product takes",
            "own": f"Fit the model to good wafers from {NAME.get(fab)}",
            "raise": f"Raise the alarm limit at {NAME.get(fab)}",
            "keep": f"Keep today's limits on beside the model at {NAME.get(fab)}",
            "upgrade": f"Upgrade {NAME.get(fab)} from {VERSION.get(fab)} to {LATEST}"}[kind]


def short(c: dict) -> str:
    """The text in a cell of the board."""
    if c["id"] == "same":
        return "same" if c["ok"] else f"{c['differ']} differ"
    if c["id"] == "back":
        return "none lost" if c["ok"] else f"loses {c['lost']}"
    if c["id"] == "proof":
        return f"{c['caught']} of {c['n']}"
    if c["id"] == "false":
        return "no good wafers" if c["rate"] is None else f"{c['rate']}%"
    return f"{c['version']} installed"


def sentence(c: dict) -> str:
    if c["id"] == "same":
        if not c["n"]:
            return "There is no wafer to compare."
        if c["ok"]:
            return f"Product and notebook give the same score on all {c['n']} wafers."
        text = f"The product scores {c['differ']} of {c['n']} wafers differently from the notebook."
        if c["quiet"]:
            text += f" {count(c['quiet'], 'wafer')} the notebook flags would pass with no alarm."
        if c["extra"]:
            text += f" {count(c['extra'], 'wafer')} the notebook passes would raise an alarm."
        return text
    if c["id"] == "back":
        if not c["today"]:
            return "Today's limits catch no bad wafer here, so there is nothing to lose."
        if c["ok"]:
            return f"Every one of the {count(c['today'], 'bad wafer')} that today's limits catch is still caught."
        return f"Today's limits catch {count(c['today'], 'bad wafer')}. The model would miss {c['lost']} of them."
    if c["id"] == "proof":
        if not c["n"]:
            return "There is no confirmed bad wafer here, so the catch rate is unknown."
        text = (f"Caught {c['caught']} of {count(c['n'], 'bad wafer')}. "
                f"That proves a catch rate of at least {c['bound']}%; the rule wants 80%.")
        if not c["ok"] and c["caught"] == c["n"]:
            text += f" It would take {count(c['needed'], 'more bad wafer')}, all caught."
        return text
    if c["id"] == "false":
        if c["rate"] is None:
            return "There is no good wafer here, so the false alarm rate is unknown."
        return (f"{c['count']} of {count(c['n'], 'good wafer')} would raise a false alarm, or {c['rate']}%. "
                f"This fab accepts {c['max']:g}%.")
    return f"Product version {c['version']} is installed. The model needs {c['wanted']} or later."


def blockers(checks: list[dict]) -> list[str]:
    return [sentence(c) for c in checks if not c["ok"]]


def dress(checks: list[dict]) -> list[dict]:
    return [{"id": c["id"], "name": CHECK[c["id"]], "ok": c["ok"], "short": short(c), "text": sentence(c)}
            for c in checks]


def days(eng: float, ds: float) -> str:
    parts = [count(eng, "engineer day")] if eng else []
    parts += [count(ds, "data scientist day")] if ds else []
    return " and ".join(parts) or "no days"
