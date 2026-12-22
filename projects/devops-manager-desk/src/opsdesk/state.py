from datetime import date, timedelta
from threading import RLock

from . import metrics, readiness, seed


class Desk:
    def __init__(self):
        self.lock = RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.actions = [dict(a) for a in seed.ACTIONS]
            self.goals = [dict(g) for g in seed.GOALS]
            self.rotation = list(seed.ROTATION)
            self.pages = seed.pages()
            self.deploys = seed.deploys()
            self.files = {s[0]: {"manifest": seed.manifest(s[0]), "terraform": seed.terraform(s[0])}
                          for s in seed.SERVICES}
            self.one_on_ones: list[dict] = []

    def engineer(self, eid: str) -> dict:
        for e in seed.ENGINEERS:
            if e["id"] == eid:
                return e
        raise KeyError(eid)

    def action(self, aid: int) -> dict:
        for a in self.actions:
            if a["id"] == aid:
                return a
        raise KeyError(aid)

    def services(self) -> list[dict]:
        out = []
        for name, owner, *_, cost, before in seed.SERVICES:
            r = readiness.review(**self.files[name])
            out.append({"name": name, "owner": owner, "cost": cost, "cost_change_percent": round(100 * (cost - before)
                        / before), **metrics.delivery(self.deploys[name]), "ready": r["ready"],
                        "blockers": r["blockers"]})
        return out

    def add_action(self, title: str, owner: str | None, source: str) -> dict:
        with self.lock:
            for a in self.actions:
                if a["title"] == title and not a["done"]:
                    return a
            a = {"id": max(x["id"] for x in self.actions) + 1, "incident": source, "title": title, "owner": owner,
                 "due_in": 14, "done": False}
            self.actions.append(a)
            return a

    def facts(self, eid: str) -> dict:
        e = self.engineer(eid)
        mine = [a for a in self.actions if a["owner"] == eid]
        pages = [p for p in self.pages if p["engineer"] == eid]
        return {"id": eid, "name": e["name"], "level": e["level"], "pages": len(pages),
                "night_pages": sum(metrics.is_night(p["hour"]) for p in pages),
                "incidents": [i["title"] for i in seed.INCIDENTS if i["lead"] == eid],
                "open": [a["title"] for a in mine if not a["done"] and a["due_in"] >= 0],
                "overdue": [a["title"] for a in mine if not a["done"] and a["due_in"] < 0],
                "finished": [a["title"] for a in mine if a["done"]],
                "goals": [g["title"] for g in self.goals if g["engineer"] == eid]}

    def snapshot(self) -> dict:
        with self.lock:
            today = date.today()
            load = metrics.load(seed.ENGINEERS, self.pages, self.rotation)
            actions = [{**a, "due": (today + timedelta(a["due_in"])).isoformat(),
                        "overdue": not a["done"] and a["due_in"] < 0} for a in self.actions]
            services = self.services()
            top = load[0]
            total_night = sum(r["night_pages"] for r in load)
            overdue = [a for a in actions if a["overdue"]]
            blocked = [s["name"] for s in services if not s["ready"]]
            cost = sum(s["cost"] for s in services)
            return {
                "headline": [
                    {"label": "Night pages on one person", "value": f"{top['night_pages']} of {total_night}",
                     "note": top["name"]},
                    {"label": "Overdue incident actions", "value": str(len(overdue)),
                     "note": f"{sum(a['owner'] is None for a in overdue)} with no owner"},
                    {"label": "Services not ready for production", "value": str(len(blocked)),
                     "note": ", ".join(blocked) or "all pass"},
                    {"label": "AWS spend this month", "value": f"${cost:,}",
                     "note": max(services, key=lambda s: s["cost_change_percent"])["name"] + " grew fastest"},
                ],
                "engineers": seed.ENGINEERS, "load": load, "rotation": self.rotation,
                "week_starts": [(today + timedelta(days=7 * (i + 1) - today.weekday())).isoformat() for i in range(4)],
                "warnings": metrics.rotation_warnings(self.rotation, load),
                "incidents": [{**i, "date": (today - timedelta(i["days_ago"])).isoformat()} for i in seed.INCIDENTS],
                "actions": actions, "services": services, "goals": self.goals, "one_on_ones": self.one_on_ones,
            }
