"""Threat hunts: saved questions over the week, marking which hits no deployed rule had raised."""

from __future__ import annotations

from .detections import RULES
from .world import EVENTS, NETWORKS, PEOPLE


def _unusual(e) -> bool:
    return e.ip not in PEOPLE.get(e.actor, {}).get("usual", [e.ip])


HUNTS = {
    "data_from_new_place": ("Who touched member data from a network they never use?", lambda e: ("member" in e.target.lower()) and _unusual(e), "service_account_new_network"),
    "night_exports": ("What left the data warehouse between midnight and 6am?", lambda e: e.action == "warehouse.export" and e.time.split()[1] < "06:00",
                      "service_account_new_network"),
    "console_changes": ("Which cloud changes were made by hand instead of in code?", lambda e: e.detail.get("via") == "web console", "database_open_to_internet"),
}


def run(hunt_id: str, deployed: dict[str, int]) -> dict:
    question, match, rule_id = HUNTS[hunt_id]
    covered = {e.id for r, t in deployed.items() for hit in RULES[r].match(EVENTS, t) for e in hit}
    rows = [{"time": e.time, "who": e.actor, "action": e.action, "target": e.target, "from": NETWORKS.get(e.ip, e.ip), "alerted": e.id in covered}
            for e in EVENTS if match(e)]
    gap = any(not r["alerted"] for r in rows)
    return {"question": question, "rows": rows, "gap": gap, "suggested_rule": rule_id if gap and rule_id not in deployed else None}
