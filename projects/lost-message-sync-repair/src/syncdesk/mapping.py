"""The two systems name and write the same facts differently. This is the whole translation."""

from datetime import date

STATUSES = ("Backlog", "Todo", "In Progress", "Done", "Cancelled")
PRIORITIES = ("urgent", "high", "medium", "low", "none")
STATE_IDS = {name: f"5a1e0000-0000-4000-8000-00000000000{n}" for n, name in enumerate(STATUSES, 1)}
STATE_NAMES = {uuid: name for name, uuid in STATE_IDS.items()}
STAGES = dict(zip(STATUSES, ("NEW", "QUEUED", "WORKING", "CLOSED", "DROPPED")))
STAGE_NAMES = {stage: name for name, stage in STAGES.items()}
URGENCY = dict(zip(PRIORITIES, (1, 2, 3, 4, 0)))
URGENCY_NAMES = {number: name for name, number in URGENCY.items()}
LABELS = {"title": "Title", "priority": "Priority", "status": "Status", "due": "Due date"}
TITLE_LIMIT = 80


def to_old_date(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d.%m.%Y")


def from_old_date(text: str) -> str:
    day, month, year = text.split(".")
    return date(int(year), int(month), int(day)).isoformat()


def from_item(item: dict) -> dict:
    return {
        "title": item["name"],
        "priority": item["priority"],
        "status": STATE_NAMES[item["state_id"]],
        "due": item["target_date"],
    }


def to_item(values: dict) -> dict:
    write = {"title": "name", "priority": "priority", "status": "state_id", "due": "target_date"}
    return {write[k]: STATE_IDS[v] if k == "status" else v for k, v in values.items()}


def from_ticket(ticket: dict) -> dict:
    return {
        "title": ticket["subject"],
        "priority": URGENCY_NAMES[ticket["urgency"]],
        "status": STAGE_NAMES[ticket["stage"]],
        "due": from_old_date(ticket["due"]),
    }


def to_ticket(values: dict) -> dict:
    write = {"title": "subject", "priority": "urgency", "status": "stage", "due": "due"}
    convert = {"title": str, "priority": URGENCY.get, "status": STAGES.get, "due": to_old_date}
    return {write[k]: convert[k](v) for k, v in values.items()}


def old_wording(name: str, value: str) -> str:
    """The value as the old system itself writes it."""
    key, raw = next(iter(to_ticket({name: value}).items()))
    return str(raw) if key in ("subject", "due") else f"{key} {raw}"
