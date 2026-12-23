"""The orchestration layer: goal breakdown, routing, authorization, approvals and audit."""

import csv
import hashlib
import io
import json
import threading
from datetime import UTC, datetime

from .catalog import ACTION_LABELS, APPROVERS, LEVELS, MODELS, PEOPLE, PLAYBOOKS

GENESIS = "0" * 64
AUDIT_FIELDS = ["seq", "at", "actor", "event", "task", "detail", "prev", "hash"]


class Refused(Exception):
    def __init__(self, message, status=403):
        super().__init__(message)
        self.status = status


def rank(level):
    return LEVELS.index(level)


def digest(row):
    body = json.dumps({k: row[k] for k in AUDIT_FIELDS if k != "hash"}, sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


def verify(rows):
    prev = GENESIS
    for row in rows:
        if row["prev"] != prev or digest(row) != row["hash"]:
            return {"ok": False, "rows": len(rows), "broken_at": row["seq"]}
        prev = row["hash"]
    return {"ok": True, "rows": len(rows), "broken_at": None}


class Hub:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.models = {m["id"]: True for m in MODELS}
            self.tasks = {}
            self.goal = None
            self.audit = []

    def log(self, actor, event, task="", detail=""):
        row = {"seq": len(self.audit) + 1, "at": datetime.now(UTC).isoformat(timespec="seconds"),
               "actor": actor, "event": event, "task": task, "detail": detail,
               "prev": self.audit[-1]["hash"] if self.audit else GENESIS}
        row["hash"] = digest(row)
        self.audit.append(row)

    def route(self, level, region):
        for model in MODELS:
            if self.models[model["id"]] and model["region"] == region and rank(model["max_level"]) >= rank(level):
                return model["id"]
        return None

    def break_down(self, playbook, customer_region, requester):
        if playbook not in PLAYBOOKS:
            raise Refused("Unknown goal", 422)
        if customer_region not in ("US", "CN"):
            raise Refused("Unknown customer region", 422)
        if requester not in PEOPLE:
            raise Refused("Unknown person", 422)
        with self.lock:
            self.tasks = {}
            self.goal = {"playbook": playbook, "label": PLAYBOOKS[playbook]["label"],
                         "customer_region": customer_region, "requester": requester}
            self.log(requester, "goal.received", detail=f"{self.goal['label']} (customer region {customer_region})")
            for spec in PLAYBOOKS[playbook]["steps"]:
                region = customer_region if spec["customer"] else "US"
                task = dict(spec, region=region, status="waiting", model=None, reason="", approved_by=None)
                self.tasks[task["key"]] = task
                self.log("hub", "task.assigned", task["key"],
                         f"{task['dept']} / {PEOPLE[task['owner']]['name']}; data {task['level']}; region {region}")
            self.advance()

    def advance(self):
        """Run every task whose inputs are done until it reaches a gate."""
        moved = True
        while moved:
            moved = False
            for task in self.tasks.values():
                if task["status"] in ("done", "rejected"):
                    continue
                if any(self.tasks[k]["status"] != "done" for k in task["after"]):
                    continue
                status, reason, model = self.gate(task)
                if (status, reason, model) == (task["status"], task["reason"], task["model"]):
                    continue
                task.update(status=status, reason=reason, model=model)
                moved = True
                self.log("hub", f"task.{status}", task["key"], reason or f"model {model}")

    def gate(self, task):
        owner = PEOPLE[task["owner"]]
        if rank(owner["clearance"]) < rank(task["level"]):
            return "blocked", f"{owner['name']} is not cleared for {task['level']} data", None
        model = self.route(task["level"], task["region"])
        if not model:
            place = "China" if task["region"] == "CN" else "US"
            return "blocked", f"No approved model for {task['level']} data in the {place} region", None
        if task["action"] != "internal" and not task["approved_by"]:
            dept, role = APPROVERS[task["action"]]
            return "approval", f"Needs a person: {dept} {role}", model
        return "done", "", model

    def decide(self, key, person, approve):
        with self.lock:
            task = self.tasks.get(key)
            if not task:
                raise Refused("No such task", 404)
            if person not in PEOPLE:
                raise Refused("Unknown person", 422)
            if task["status"] != "approval":
                raise Refused("This task is not waiting for approval", 409)
            who = PEOPLE[person]
            dept, role = APPROVERS[task["action"]]
            problem = ""
            if person == self.goal["requester"]:
                problem = f"{who['name']} asked for this goal and cannot approve it (separation of duties)"
            elif (who["dept"], who["role"]) != (dept, role):
                problem = f"Only a {dept} {role} can approve: {ACTION_LABELS[task['action']].lower()}"
            if problem:
                self.log(person, "approval.refused", key, problem)
                raise Refused(problem)
            if approve:
                task["approved_by"] = person
                self.log(person, "approval.granted", key, ACTION_LABELS[task["action"]])
                self.advance()
            else:
                task.update(status="rejected", reason=f"Rejected by {who['name']}")
                self.log(person, "approval.rejected", key, ACTION_LABELS[task["action"]])

    def set_model(self, model_id, on, actor):
        with self.lock:
            if model_id not in self.models:
                raise Refused("No such model", 404)
            self.models[model_id] = on
            self.log(actor, "model.on" if on else "model.off", detail=model_id)
            # Finished work keeps the model that did it; open work is routed again.
            self.advance()

    def inbox(self, person):
        """What one person's agent receives: its own tasks, and only status from other departments."""
        if person not in PEOPLE:
            raise Refused("Unknown person", 422)
        with self.lock:
            mine = [t for t in self.tasks.values() if t["owner"] == person]
            tasks = [{
                "id": t["key"], "title": t["title"], "status": t["status"], "data_class": t["level"],
                "system": t["system"], "model": t["model"],
                "from_other_departments": [
                    {"department": self.tasks[k]["dept"], "status": self.tasks[k]["status"],
                     "decision": "approved" if self.tasks[k]["approved_by"] else "no approval needed"}
                    for k in t["after"] if self.tasks[k]["dept"] != t["dept"]],
            } for t in mine]
            self.log("hub", "agent.dispatch", detail=f"{len(tasks)} task(s) to {PEOPLE[person]['name']}'s agent")
            return {"person": PEOPLE[person]["name"], "tasks": tasks}

    def state(self):
        with self.lock:
            return {
                "goal": self.goal,
                "tasks": [dict(t, owner_name=PEOPLE[t["owner"]]["name"], action_label=ACTION_LABELS[t["action"]],
                               note=t["note"] if t["status"] == "done" else "") for t in self.tasks.values()],
                "models": [dict(m, on=self.models[m["id"]]) for m in MODELS],
                "people": [dict(p, id=i) for i, p in PEOPLE.items()],
                "playbooks": [{"id": i, "label": p["label"]} for i, p in PLAYBOOKS.items()],
                "audit": [dict(r) for r in self.audit],
            }

    def audit_csv(self):
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=AUDIT_FIELDS)
        writer.writeheader()
        with self.lock:
            writer.writerows(self.audit)
        return out.getvalue()

    def tamper_check(self):
        """Edit a copy of one row and show that the chain check finds it. The real log is untouched."""
        with self.lock:
            copy = [dict(r) for r in self.audit]
        if not copy:
            raise Refused("The audit log is empty", 409)
        target = copy[len(copy) // 2]
        target["actor"] = "someone-else"
        return {"edited_row": target["seq"], "result": verify(copy)}
