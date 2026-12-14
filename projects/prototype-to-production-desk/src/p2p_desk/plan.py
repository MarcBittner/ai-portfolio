"""Promotion plan: which prototypes go to production this quarter, against support capacity."""

from p2p_desk import catalog

PROPOSED = ["P1", "P4"]
ASK_ALL_HIGH_VALUE = ["P1", "P4", "P7"]


def evaluate(promote: list[str]) -> dict:
    promote = [p for p in dict.fromkeys(promote) if p in catalog.PR_BY_ID]
    cards = [catalog.prototype_card(catalog.PR_BY_ID[p]) for p in promote]
    blocked = [{"id": c["id"], "why": f"{c['id']} {c['name']} is {c['status'].replace('-', ' ')}: "
                + "; ".join(c["missing"] + c["data_blockers"])}
               for c in cards if c["status"] != "ready"]
    hours_saved = sum(c["hours_saved_week"] for c in cards)
    support = sum(c["support_hours_week"] for c in cards)
    users = sum(c["users"] for c in cards)
    cap = catalog.SUPPORT_HOURS_WEEK
    return {"promote": promote, "hours_saved_week": hours_saved, "support_hours_week": support,
            "capacity_hours_week": cap, "users": users, "within_capacity": support <= cap,
            "blocked": blocked, "net_hours_week": hours_saved - support,
            "ok": not blocked and support <= cap}


def rules_note(ev: dict) -> str:
    if not ev["promote"]:
        return "No prototype is selected for promotion."
    ids = ", ".join(ev["promote"])
    if ev["blocked"]:
        return (f"Promoting {ids} cannot go ahead: {ev['blocked'][0]['why']}. "
                f"It would have freed {ev['hours_saved_week']} staff hours a week.")
    fit = "fits" if ev["within_capacity"] else \
        f"is over the {ev['capacity_hours_week']} hours of weekly support capacity"
    return (f"Promote {ids}: frees {ev['hours_saved_week']} staff hours a week for "
            f"{ev['users']} users and needs {ev['support_hours_week']} support hours a week, "
            f"which {fit}. Net {ev['net_hours_week']} hours a week.")
