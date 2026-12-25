from .engine import NEW, OLD


def phase(running: bool, serving: str, done: int | None, total: int) -> str:
    if running:
        return "running"
    if serving == NEW:
        return "live"
    if done is None:
        return "not_started"
    return "built" if done >= total else "stopped"


def next_move(phase: str, finding: dict | None, failed_checks: list[dict], done: int | None) -> dict:
    """Who has to act, on what, and which button does it."""
    if phase == "running":
        return {"owner": "release", "action": "kill", "also": ["load"],
                "text": "The worker is building. Kill it to see a crash: finished batches stay saved."}
    if phase == "live":
        return {"owner": "release", "action": "roll-back", "also": ["load"],
                "text": f"Nothing is left to do here. The {OLD} table is still there, so you can go back in one step."}
    if failed_checks:
        start = "run" if phase != "built" else "cut-over"
        return {"owner": "customer", "action": f"fix/{failed_checks[0]['id']}", "also": [start, "load"],
                "text": "The customer's administrator has to run the statement under each failed check. "
                        "The product has no right to do it."}
    if phase == "not_started":
        return {"owner": "release", "action": "run", "also": ["load"],
                "text": "Preflight passes. The new scores are built beside the old ones while users keep working."}
    if phase == "stopped":
        return {"owner": "release", "action": "run", "also": ["load"],
                "text": f"Continue with batch {done + 1}. Finished batches are not built again."}
    if finding:
        return {"owner": "release", "action": "rebuild", "also": ["cut-over", "load"],
                "text": "Their records changed after their batch was built. Rebuild only those patients, then cut over again."}
    return {"owner": "release", "action": "cut-over", "also": ["load"],
            "text": "Every batch is built. The cut-over first compares each score with the records held now."}
