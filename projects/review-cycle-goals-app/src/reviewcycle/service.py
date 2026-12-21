"""Review-cycle rules. Every write goes through here so the API and the tests share one definition."""

from datetime import UTC, datetime

from reviewcycle import seed
from reviewcycle.store import db


class Rule(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def reset() -> None:
    d = db()
    for name in ("people", "cycles", "goals", "reviews", "audit"):
        d[name].drop()
    d.people.insert_many(seed.PEOPLE)
    d.cycles.insert_one(dict(seed.CYCLE))
    for i, (who, title, weight, progress) in enumerate(seed.GOALS):
        d.goals.insert_one({"_id": f"g{i}", "cycle": seed.CYCLE["_id"], "employee": who,
                            "title": title, "weight": weight, "progress": progress})
    for who, own, mgr in seed.REVIEWS:
        d.reviews.insert_one({"_id": f"{seed.CYCLE['_id']}:{who}", "cycle": seed.CYCLE["_id"],
                              "employee": who, "self": own, "manager": mgr})
    d.audit.insert_one(_entry("system", "seed", "sample data loaded"))


def _entry(actor: str, action: str, detail: str) -> dict:
    return {"at": datetime.now(UTC).isoformat(timespec="seconds"), "actor": actor,
            "action": action, "detail": detail}


def log(actor: str, action: str, detail: str) -> None:
    db().audit.insert_one(_entry(actor, action, detail))


def person(pid: str) -> dict:
    p = db().people.find_one({"_id": pid})
    if not p:
        raise Rule(401, "unknown user")
    return p


def cycle() -> dict:
    return db().cycles.find_one({}) or {}


def require_open() -> dict:
    c = cycle()
    if c.get("status") != "open":
        raise Rule(409, f"the cycle is {c.get('status')}; it is read-only")
    return c


def can_view(viewer: dict, employee_id: str) -> bool:
    if viewer["role"] == "hr" or viewer["_id"] == employee_id:
        return True
    target = db().people.find_one({"_id": employee_id})
    return bool(target) and target["manager"] == viewer["_id"]


def goals_for(viewer: dict, employee_id: str) -> list[dict]:
    if not can_view(viewer, employee_id):
        raise Rule(403, "you can only see your own goals and your reports'")
    return list(db().goals.find({"employee": employee_id}).sort("_id", 1))


def require_employee(viewer: dict) -> None:
    if viewer["role"] != "employee":
        raise Rule(403, "goals and self-reviews belong to employees")


def add_goal(viewer: dict, title: str, weight: int) -> dict:
    require_employee(viewer)
    require_open()
    title = title.strip()
    if not title:
        raise Rule(422, "a goal needs a title")
    used = sum(g["weight"] for g in db().goals.find({"employee": viewer["_id"]}))
    if used + weight > 100:
        raise Rule(409, f"weights would total {used + weight}; the limit is 100 ({100 - used} left)")
    gid = f"g{db().goals.count_documents({}) + 100}"
    doc = {"_id": gid, "cycle": cycle()["_id"], "employee": viewer["_id"],
           "title": title, "weight": weight, "progress": 0}
    db().goals.insert_one(doc)
    log(viewer["_id"], "goal.add", title)
    return doc


def set_progress(viewer: dict, goal_id: str, progress: int) -> dict:
    require_open()
    g = db().goals.find_one({"_id": goal_id})
    if not g:
        raise Rule(404, "no such goal")
    if g["employee"] != viewer["_id"]:
        raise Rule(403, "only the goal's owner can update progress")
    db().goals.update_one({"_id": goal_id}, {"$set": {"progress": progress}})
    log(viewer["_id"], "goal.progress", f"{g['title']} -> {progress}%")
    return db().goals.find_one({"_id": goal_id})


def review_for(viewer: dict, employee_id: str) -> dict:
    if not can_view(viewer, employee_id):
        raise Rule(403, "you can only see your own review and your reports'")
    r = db().reviews.find_one({"employee": employee_id}) or {"employee": employee_id, "self": None, "manager": None}
    return r


def submit_review(viewer: dict, employee_id: str, kind: str, rating: int, text: str) -> dict:
    c = require_open()
    text = text.strip()
    if len(text) < 10:
        raise Rule(422, "write at least a sentence (10 characters)")
    rid = f"{c['_id']}:{employee_id}"
    existing = db().reviews.find_one({"_id": rid}) or {}
    if kind == "self":
        if viewer["_id"] != employee_id or viewer["role"] != "employee":
            raise Rule(403, "only the employee writes their self-review")
        if existing.get("self"):
            raise Rule(409, "the self-review is already submitted")
    else:
        target = db().people.find_one({"_id": employee_id})
        if not target or target["manager"] != viewer["_id"]:
            raise Rule(403, "only the manager of this employee writes the manager review")
        if not existing.get("self"):
            raise Rule(409, "the employee has not submitted a self-review yet")
        if existing.get("manager"):
            raise Rule(409, "the manager review is already submitted")
    db().reviews.update_one({"_id": rid}, {"$set": {"cycle": c["_id"], "employee": employee_id,
                                                    kind: {"rating": rating, "text": text}}}, upsert=True)
    log(viewer["_id"], f"review.{kind}", f"for {employee_id}, rating {rating}")
    return db().reviews.find_one({"_id": rid})


def set_status(viewer: dict, status: str) -> dict:
    if viewer["role"] != "hr":
        raise Rule(403, "only HR opens or closes a cycle")
    c = cycle()
    order = {"open": "closed", "closed": "open"}
    if order.get(c["status"]) != status:
        raise Rule(409, f"cannot go from {c['status']} to {status}")
    db().cycles.update_one({"_id": c["_id"]}, {"$set": {"status": status}})
    log(viewer["_id"], "cycle.status", status)
    return cycle()


def summary(viewer: dict) -> list[dict]:
    if viewer["role"] != "hr":
        raise Rule(403, "the cycle summary is for HR")
    pipeline = [
        {"$match": {"role": "employee"}},
        {"$lookup": {"from": "goals", "localField": "_id", "foreignField": "employee", "as": "g"}},
        {"$lookup": {"from": "reviews", "localField": "_id", "foreignField": "employee", "as": "r"}},
        {"$project": {
            "team": 1,
            "progress": {"$avg": "$g.progress"},
            "self_done": {"$size": {"$filter": {"input": "$r", "cond": {"$ne": ["$$this.self", None]}}}},
            "mgr_done": {"$size": {"$filter": {"input": "$r", "cond": {"$ne": ["$$this.manager", None]}}}},
        }},
        {"$group": {"_id": "$team", "people": {"$sum": 1}, "avg_progress": {"$avg": "$progress"},
                    "self_done": {"$sum": "$self_done"}, "mgr_done": {"$sum": "$mgr_done"}}},
        {"$sort": {"_id": 1}},
    ]
    return [{"team": r["_id"], "people": r["people"], "avg_progress": round(r["avg_progress"] or 0),
             "self_done": r["self_done"], "mgr_done": r["mgr_done"]} for r in db().people.aggregate(pipeline)]


def weighted_progress(goals: list[dict]) -> int:
    total = sum(g["weight"] for g in goals)
    return round(sum(g["weight"] * g["progress"] for g in goals) / total) if total else 0
