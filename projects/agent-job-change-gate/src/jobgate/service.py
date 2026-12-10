"""Proposals, approvals and rollback for one workspace."""

import threading

from . import audit, operations, policy, scheduler

APPROVERS = ["finance-controller", "platform-lead"]
APPROVER_TEAM = {"finance-controller": "finance", "platform-lead": "platform"}


class Refused(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class Workspace:
    def __init__(self):
        self.lock = threading.RLock()
        self.jobs = scheduler.seed()
        self.version = 1
        self.proposals: dict[str, dict] = {}
        self.log: list[dict] = []
        self.history: list[tuple[str, dict]] = []

    def propose(self, agent: str, ops: list, request: str = "") -> dict:
        with self.lock:
            if agent not in policy.AGENTS:
                raise Refused(403, "unknown agent")
            if not ops or len(ops) > 10:
                raise Refused(422, "send between 1 and 10 operations")
            if len(self.proposals) >= 100:
                raise Refused(429, "this workspace is full; press Reset")
            try:
                ops = [operations.validate(o, self.jobs) for o in ops]
            except operations.Invalid as e:
                audit.append(self.log, agent, "refused", str(e))
                raise Refused(422, str(e)) from e
            pid = f"CHG-{len(self.proposals) + 1:03d}"
            changes = [operations.describe(o, self.jobs) for o in ops]
            result = policy.check(agent, ops, self.jobs)
            p = {
                "id": pid,
                "agent": agent,
                "request": request,
                "ops": ops,
                "changes": changes,
                "base_version": self.version,
                "status": result["verdict"],
                **result,
            }
            self.proposals[pid] = p
            audit.append(self.log, agent, "proposed", f"{pid}: {'; '.join(changes)}")
            rules = ", ".join(sorted({f["rule"] for f in p["findings"]})) or "no rule raised"
            audit.append(self.log, "policy", p["verdict"], f"{pid}: {rules}")
            if p["verdict"] == "auto_apply":
                self._apply(p, "policy")
            return p

    def _apply(self, p: dict, actor: str) -> None:
        self.history.append((p["id"], self.jobs))
        self.jobs = operations.apply(p["ops"], self.jobs)
        self.version += 1
        p["status"] = "applied"
        audit.append(self.log, actor, "applied", f"{p['id']}: schedule is now v{self.version}")

    def decide(self, pid: str, who: str, approve: bool) -> dict:
        with self.lock:
            p = self.proposals.get(pid)
            if not p:
                raise Refused(404, "no such change")
            if who in policy.AGENTS:
                audit.append(self.log, who, "refused", f"{pid}: an agent tried to approve")
                raise Refused(403, "agents cannot approve changes")
            if who not in APPROVERS:
                raise Refused(403, "unknown approver")
            if p["status"] != "needs_approval":
                raise Refused(409, f"{pid} is {p['status']}, not waiting for approval")
            owner = policy.AGENTS[p["agent"]]["team"]
            if APPROVER_TEAM[who] != owner:
                audit.append(self.log, who, "refused", f"{pid}: wrong team")
                raise Refused(403, f"only the {owner} owner can decide this change")
            if not approve:
                p["status"] = "rejected"
                audit.append(self.log, who, "rejected", pid)
                return p
            if p["base_version"] != self.version:
                p["status"] = "stale"
                text = f"{pid}: checked against v{p['base_version']}, schedule is v{self.version}"
                audit.append(self.log, who, "stale", text)
                raise Refused(409, "the schedule changed since this was checked; propose it again")
            audit.append(self.log, who, "approved", pid)
            self._apply(p, who)
            return p

    def rollback(self, who: str) -> dict:
        with self.lock:
            if who not in APPROVERS:
                raise Refused(403, "only a person can roll back")
            if not self.history:
                raise Refused(409, "nothing to roll back")
            pid, previous = self.history[-1]
            owner = policy.AGENTS[self.proposals[pid]["agent"]]["team"]
            if APPROVER_TEAM[who] != owner:
                raise Refused(403, f"only the {owner} owner can roll this back")
            self.history.pop()
            self.jobs = previous
            self.version += 1
            self.proposals[pid]["status"] = "rolled_back"
            audit.append(self.log, who, "rolled_back", f"{pid}: restored as v{self.version}")
            return self.proposals[pid]

    def state(self) -> dict:
        with self.lock:
            return {
                "version": self.version,
                "jobs": scheduler.table(self.jobs),
                "log": self.log,
                "audit": audit.verify(self.log),
                "can_roll_back": bool(self.history),
            }
