"""In-memory state: the shared People record, the simulated outbox and the audit trail."""

from __future__ import annotations

import copy

from . import data

employees: list[dict] = []
absences: list[dict] = []
onboarding: dict[str, dict] = {}
outbox: list[dict] = []
audit: list[dict] = []
seen_events: set[str] = set()
timeoff_log: list[dict] = []


def reset() -> None:
    employees[:] = copy.deepcopy(data.EMPLOYEES)
    absences[:] = copy.deepcopy(data.ABSENCES)
    onboarding.clear()
    onboarding.update(copy.deepcopy(data.ONBOARDING))
    for lst in (outbox, audit, timeoff_log):
        lst.clear()
    seen_events.clear()


def send(channel: str, to: str, subject: str, stage: str) -> dict:
    msg = {"n": len(outbox) + 1, "channel": channel, "to": to, "subject": subject, "stage": stage, "simulated": True}
    outbox.append(msg)
    return msg


def log(actor: str, action: str, detail: str) -> None:
    audit.append({"n": len(audit) + 1, "actor": actor, "action": action, "detail": detail})


reset()
