import copy
import threading

from . import data
from .budget import allowed_bad_minutes, budget_left, burn_rate, decide

REPEAT_AT = 2


class Store:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.services = copy.deepcopy(data.SERVICES)
        self.incidents = copy.deepcopy(data.INCIDENTS)
        self.toil = copy.deepcopy(data.TOIL)
        self.automated: set[str] = set()

    def service(self, service_id: str) -> dict | None:
        return next((s for s in self.services if s["id"] == service_id), None)

    def record_outage(self, service: dict, minutes: int, cause: str) -> None:
        service["bad_30d"] += minutes
        service["bad_1h"] = min(60.0, service["bad_1h"] + minutes)
        number = 1 + max(int(i["id"].split("-")[1]) for i in self.incidents)
        self.incidents.append({"id": f"INC-{number}", "service": service["id"], "day": "Today", "cause": cause, "minutes": minutes, "fix": "Open"})
        del self.incidents[len(data.INCIDENTS) : -20]

    def board(self) -> list[dict]:
        rows = []
        for s in self.services:
            left = budget_left(s["target"], s["bad_30d"])
            rows.append(
                s
                | {
                    "allowed_minutes": round(allowed_bad_minutes(s["target"]), 1),
                    "budget_left": round(left, 3),
                    "burn_1h": round(burn_rate(s["target"], s["bad_1h"], 1), 1),
                }
                | decide(s["target"], s["bad_30d"], s["bad_1h"], s["fix"])
            )
        return rows

    def repeats(self) -> list[dict]:
        groups: dict[tuple[str, str], list[dict]] = {}
        for i in self.incidents:
            groups.setdefault((i["service"], i["cause"]), []).append(i)
        found = [
            {"service": sid, "cause": cause, "count": len(items), "minutes": sum(i["minutes"] for i in items), "ids": [i["id"] for i in items]}
            for (sid, cause), items in groups.items()
            if len(items) >= REPEAT_AT
        ]
        return sorted(found, key=lambda r: -r["minutes"])

    def postmortem(self, incident_id: str) -> str | None:
        first = next((i for i in self.incidents if i["id"] == incident_id), None)
        if not first:
            return None
        same = [i for i in self.incidents if (i["service"], i["cause"]) == (first["service"], first["cause"])]
        service = self.service(first["service"])
        total = sum(i["minutes"] for i in same)
        share = total / allowed_bad_minutes(service["target"])
        lines = [
            f"Blameless postmortem: {first['cause']}",
            f"Service: {service['name']} ({service['runs_on']})",
            f"Impact: {total} bad minutes in {len(same)} incidents, {share:.0%} of the 30 day error budget",
            "",
            "Timeline",
            *[f"  {i['day']}  {i['id']}  {i['minutes']} min  Response: {i['fix']}" for i in same],
            "",
            "What the pattern says",
            "  The same cause returned, so the response treated the symptom." if len(same) >= REPEAT_AT else "  First time seen. Find out why it was possible.",
            "",
            "To fill in as a team (systems and decisions, not people)",
            "  Root cause:",
            "  Why monitoring did or did not catch it first:",
            "  Permanent fix, owner and date:",
            "  Test that proves it cannot return:",
        ]
        return "\n".join(lines) + "\n"

    def toil_report(self) -> dict:
        items = [t | {"hours": round(t["minutes"] * t["per_month"] / 60, 1), "automated": t["id"] in self.automated} for t in self.toil]
        total = sum(t["minutes"] * t["per_month"] for t in self.toil) / 60
        removed = sum(t["minutes"] * t["per_month"] for t in self.toil if t["id"] in self.automated) / 60
        return {
            "items": sorted(items, key=lambda t: -t["hours"]),
            "hours_before": round(total, 1),
            "hours_now": round(total - removed, 1),
            "reduction": round(removed / total, 3),
        }
