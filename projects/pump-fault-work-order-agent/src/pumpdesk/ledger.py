"""Work orders and what became of them. Value counts only when a technician confirms the fault."""
from threading import Lock

from .site import Site

REVIEWS = {"approved", "rejected"}


class Ledger:
    def __init__(self):
        self.lock = Lock()
        self.orders: dict[str, dict] = {}

    def reset(self):
        with self.lock:
            self.orders.clear()

    def draft(self, site: Site, case: dict) -> dict:
        key = f"{site.id}:{case['asset']}"
        with self.lock:
            if key not in self.orders or self.orders[key]["status"] == "draft":
                self.orders[key] = {**case["work_order"], "id": key, "site": site.id, "cause": case["cause"],
                                    "status": "draft", "edited": False, "reason": "", "found": None}
            return dict(self.orders[key])

    def review(self, key: str, decision: str, title: str, reason: str) -> dict:
        with self.lock:
            order = self.orders[key]
            if order["status"] != "draft":
                raise ValueError("This work order has already been reviewed")
            if decision not in REVIEWS:
                raise ValueError("Decision must be approved or rejected")
            if decision == "rejected" and not reason.strip():
                raise ValueError("Say why you are rejecting it, so the team can fix the agent")
            title = title.strip()
            if title and title != order["title"]:
                order.update(title=title, edited=True)
            order.update(status=decision, reason=reason.strip())
            return dict(order)

    def outcome(self, key: str, found: bool) -> dict:
        with self.lock:
            order = self.orders[key]
            if order["status"] != "approved":
                raise ValueError("Approve the work order before recording what was found")
            order.update(status="closed", found=found)
            return dict(order)

    def summary(self, site: Site) -> dict:
        with self.lock:
            orders = [dict(o) for o in self.orders.values() if o["site"] == site.id]
        reviewed = [o for o in orders if o["status"] != "draft"]
        used = [o for o in reviewed if o["status"] != "rejected"]
        value = []
        for o in orders:
            if o["status"] == "closed" and o["found"] and o["cause"]:
                e = site.asset(o["asset"])
                avoided = e.downtime_hours_if_failed * site.downtime_cost_per_hour
                value.append({"asset": o["asset"], "hours": e.downtime_hours_if_failed, "avoided": avoided,
                              "repair": e.repair_cost, "net": avoided - e.repair_cost})
        return {"alarms": len(site.alarms), "drafted": len(orders), "reviewed": len(reviewed), "used": len(used),
                "edited": sum(o["edited"] for o in used), "rejected": len(reviewed) - len(used),
                "value": value, "net_value": sum(v["net"] for v in value),
                "cost_per_hour": site.downtime_cost_per_hour, "orders": orders,
                "feedback": [f"{o['asset']}: {o['reason']}" for o in orders if o["status"] == "rejected"]
                + [f"{o['asset']}: technician did not find the drafted fault" for o in orders if o["found"] is False]}
