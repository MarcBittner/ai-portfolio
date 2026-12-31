"""One visitor's copy of the desk: live version, decisions, outbox, audit chain."""

import hashlib
import json

from . import agent, evals, systems

ROLES = {"coordinator": "Care coordinator", "nurse": "Nurse reviewer", "director": "Medical director"}
MANUAL_MINUTES, ASSISTED_MINUTES = 22, 6


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Desk:
    def __init__(self):
        self.live = "hardened"
        self.previous = None
        self.down = set()
        self.runs, self.decisions, self.outbox, self.delivered = {}, {}, {}, {}
        self.evaluated = {}
        self.audit = []

    def log(self, actor, action, record, detail=""):
        previous = self.audit[-1]["hash"] if self.audit else ""
        entry = {"n": len(self.audit) + 1, "actor": actor, "action": action, "record": record, "detail": detail}
        entry["hash"] = hashlib.sha256((previous + json.dumps(entry, sort_keys=True)).encode()).hexdigest()[:16]
        self.audit.append(entry)
        del self.audit[:-200]

    def _case(self, rid):
        if rid not in systems.REQUESTS:
            raise Refused(404, f"request_id: there is no request {rid!r}")
        return systems.REQUESTS[rid]

    def run(self, rid):
        result = agent.run(self._case(rid), self.live, self.down)
        self.runs[rid] = result
        read = [f"{t['tool']}({len(t['released'])} fields)" for t in result["trace"] if "released" in t]
        self.log(f"agent:{self.live}", "read and recommend", rid,
                 f"{result['recommendation']}; {', '.join(read)}")
        return result

    def decide(self, rid, role, action, reason):
        self._case(rid)
        if role not in ROLES:
            raise Refused(422, "role: choose coordinator, nurse or director")
        if action not in ("approve", "escalate", "deny"):
            raise Refused(422, "action: choose approve, escalate or deny")
        allowed = {"coordinator": (), "nurse": ("approve", "escalate", "deny"), "director": ("approve", "deny")}[role]
        if action not in allowed:
            self.log(role, f"refused: {action}", rid)
            raise Refused(403, f"role: a {ROLES[role].lower()} cannot {action}")
        if rid not in self.runs:
            raise Refused(409, "request_id: run the agent on this request first")
        if rid in self.decisions and self.decisions[rid]["action"] != "escalate":
            if self.decisions[rid]["action"] == action:
                return {"decision": self.decisions[rid], "write": self.write_state(rid), "repeat": True}
            raise Refused(409, "request_id: this request already has a final decision")
        if action == "deny" and len(reason.strip()) < 10:
            raise Refused(422, "reason: a denial needs a reason of 10 characters or more")
        if action == "approve" and self.runs[rid]["recommendation"] != "approve" and len(reason.strip()) < 10:
            raise Refused(422, "reason: approving against the recommendation needs 10 characters or more")
        self.decisions[rid] = {"action": action, "role": role, "reason": reason.strip()}
        self.log(role, action, rid, reason.strip())
        if action != "escalate":
            self.outbox[rid] = {
                "resourceType": "ClaimResponse", "use": "preauthorization", "status": "active",
                "identifier": [{"value": f"{rid}-{action}"}],
                "outcome": "complete", "disposition": "approved" if action == "approve" else "denied",
                "processNote": [{"text": reason.strip() or "Policy criteria met."}],
            }
            self.flush()
        return {"decision": self.decisions[rid], "write": self.write_state(rid), "repeat": False}

    def flush(self):
        if "um_platform" in self.down:
            return
        for rid in list(self.outbox):
            self.delivered[rid] = self.outbox.pop(rid)
            self.log("connector", "written to UM platform", rid)

    def write_state(self, rid):
        if rid in self.delivered:
            return {"state": "written", "body": self.delivered[rid]}
        if rid in self.outbox:
            return {"state": "waiting in outbox", "body": self.outbox[rid]}
        return {"state": "nothing to write", "body": None}

    def set_down(self, system, down):
        if system not in systems.ALLOWED:
            raise Refused(422, f"system: there is no system {system!r}")
        (self.down.add if down else self.down.discard)(system)
        self.log("tester", "outage on" if down else "outage off", system)
        self.flush()

    def evaluate(self, version):
        if version not in agent.VERSIONS:
            raise Refused(422, "version: choose draft or hardened")
        report = evals.evaluate(version)
        self.evaluated[version] = report["pass"]
        self.log("tester", "evaluated", version, "passed" if report["pass"] else "failed")
        return report

    def go_live(self, version):
        if version not in agent.VERSIONS:
            raise Refused(422, "version: choose draft or hardened")
        if not self.evaluated.get(version):
            raise Refused(409, f"version: {version} has not passed the go-live checks")
        if version != self.live:
            self.previous, self.live = self.live, version
        self.runs = {k: v for k, v in self.runs.items() if k in self.decisions}
        self.log("release owner", "go-live", version)

    def rollback(self):
        if not self.previous:
            raise Refused(409, "version: there is no earlier version to return to")
        self.live, self.previous = self.previous, None
        self.log("release owner", "rollback", self.live)

    def queue(self):
        rows = []
        for rid, case in systems.REQUESTS.items():
            r = case["um_platform"]
            rows.append({k: r[k] for k in systems.ALLOWED["um_platform"]} | {
                "recommendation": self.runs.get(rid, {}).get("recommendation"),
                "decision": self.decisions.get(rid, {}).get("action"),
            })
        return sorted(rows, key=lambda x: (x["urgency"] != "expedited", -x["received_hours_ago"]))

    def health(self):
        calls = [t for r in self.runs.values() for t in r["trace"]]
        final = [rid for rid, d in self.decisions.items() if d["action"] != "escalate"]
        ages = [systems.REQUESTS[r]["um_platform"]["received_hours_ago"] for r in final]
        by_role = {}
        for d in self.decisions.values():
            by_role[ROLES[d["role"]]] = by_role.get(ROLES[d["role"]], 0) + 1
        alerts = [f"{systems.LABELS[s]} is not answering" for s in sorted(self.down)]
        if self.outbox:
            alerts.append(f"{len(self.outbox)} decision(s) waiting to be written")
        return {
            "live": self.live, "runs": len(self.runs), "tool_calls": len(calls),
            "failed_calls": sum(not t["ok"] for t in calls), "decided": len(final),
            "waiting": len(systems.REQUESTS) - len(final),
            "turnaround_hours": round(sum(ages) / len(ages), 1) if ages else None,
            "throughput": by_role,
            "hours_returned": round(len(final) * (MANUAL_MINUTES - ASSISTED_MINUTES) / 60, 2),
            "assumption": f"assumes {MANUAL_MINUTES} minutes by hand and {ASSISTED_MINUTES} with the agent",
            "alerts": alerts, "outbox": sorted(self.outbox),
        }
