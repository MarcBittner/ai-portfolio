"""Release plan: which solutions enter the next change window, against change-board slots and support hours."""

from change_desk import catalog

PROPOSED = ["S1", "S4"]
ASK_ALL = ["S1", "S4", "S2", "S3"]


def evaluate(promote: list[str]) -> dict:
    promote = [p for p in dict.fromkeys(promote) if p in catalog.BY_ID]
    cards = [catalog.card(catalog.BY_ID[p]) for p in promote]
    blocked = [{"id": c["id"], "why": f"{c['id']} {c['name']} is {c['status']}: " + "; ".join(c["missing"])}
               for c in cards if c["status"] != "ready"]
    saved = sum(c["hours_saved_week"] for c in cards)
    support = sum(c["support_hours_week"] for c in cards)
    users = sum(c["users"] for c in cards)
    slots_ok = len(promote) <= catalog.CHANGE_SLOTS
    cap_ok = support <= catalog.SUPPORT_HOURS_WEEK
    return {"promote": promote, "hours_saved_week": saved, "support_hours_week": support,
            "capacity_hours_week": catalog.SUPPORT_HOURS_WEEK, "slots": len(promote),
            "slots_available": catalog.CHANGE_SLOTS, "within_slots": slots_ok,
            "users": users, "within_capacity": cap_ok, "blocked": blocked,
            "net_hours_week": saved - support, "ok": not blocked and slots_ok and cap_ok}


def rules_note(ev: dict) -> str:
    if not ev["promote"]:
        return "No solution is selected for this change window."
    ids = ", ".join(ev["promote"])
    if ev["blocked"]:
        return (f"Releasing {ids} cannot go ahead: {ev['blocked'][0]['why']}. "
                f"It would have freed {ev['hours_saved_week']} staff hours a week.")
    problems = []
    if not ev["within_slots"]:
        problems.append(f"{ev['slots']} changes exceed the {ev['slots_available']} change-board slots")
    if not ev["within_capacity"]:
        problems.append(f"{ev['support_hours_week']} support hours exceed the "
                        f"{ev['capacity_hours_week']} available")
    if problems:
        return f"Releasing {ids} cannot go ahead: " + "; ".join(problems) + "."
    return (f"Release {ids}: frees {ev['hours_saved_week']} staff hours a week for {ev['users']} users "
            f"and needs {ev['support_hours_week']} support hours a week, which fits the "
            f"{ev['capacity_hours_week']} available. Net {ev['net_hours_week']} hours a week.")
