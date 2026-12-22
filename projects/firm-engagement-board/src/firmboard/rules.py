"""Stage and risk are derived from tasks and document requests, never stored, so they cannot go stale."""
from datetime import date

HOURS_PER_DAY = 2.0


def stage(tasks: list[dict], missing: list[dict]) -> str:
    open_tasks = [t for t in tasks if not t["done"]]
    if not open_tasks:
        return "Complete"
    if missing and open_tasks[0]["needs_documents"]:
        return "Waiting on client"
    if "review" in open_tasks[0]["title"].lower():
        return "In review"
    return "In progress"


def risk(due: date, today: date, tasks: list[dict], missing: list[dict]) -> tuple[str, str]:
    remaining = float(sum(t["estimate_hours"] for t in tasks if not t["done"]))
    if remaining == 0:
        return "ok", "All tasks done"
    days = (due - today).days
    if days < 0:
        return "overdue", f"{-days} days past due, {remaining:g} h of work left"
    if missing and days <= 7:
        return "at-risk", f"Due in {days} days and {len(missing)} client document(s) still missing"
    if remaining > days * HOURS_PER_DAY:
        return "at-risk", f"{remaining:g} h of work left with {days} days to go"
    return "ok", f"Due in {days} days, {remaining:g} h of work left"
