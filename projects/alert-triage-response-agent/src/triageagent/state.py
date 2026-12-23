"""The shared demo workspace: deployed rules, investigations, approvals and the incident record."""

from __future__ import annotations

import hashlib
import json
import threading

from . import agent
from .detections import RULES, SHIPPED, evaluate
from .world import EVENTS, NETWORKS, Event


class Refused(Exception):
    pass


class Workspace:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.deployed = {r: RULES[r].threshold for r in SHIPPED}
        self.cases: dict[str, dict] = {}
        self.log: list[str] = []

    def alerts(self) -> list[dict]:
        out = []
        for rule_id, threshold in self.deployed.items():
            rule = RULES[rule_id]
            for hit in rule.match(EVENTS, threshold):
                aid = f"{rule_id}:{hit[0].id}"
                case = self.cases.get(aid)
                who = hit[0].actor if len({e.actor for e in hit}) == 1 else f"{len({e.actor for e in hit})} accounts"
                out.append({"id": aid, "rule": rule_id, "title": rule.title, "severity": rule.severity, "who": who, "time": hit[0].time,
                            "source": hit[0].source, "status": case["status"] if case else "new"})
        order = {"critical": 0, "high": 1, "medium": 2}
        return sorted(out, key=lambda a: order[a["severity"]])

    def _hit(self, alert_id: str) -> tuple[str, list[Event]]:
        rule_id, _, first = alert_id.partition(":")
        if rule_id in self.deployed:
            for hit in RULES[rule_id].match(EVENTS, self.deployed[rule_id]):
                if hit[0].id == first:
                    return rule_id, hit
        raise KeyError(alert_id)

    @staticmethod
    def _status(case: dict) -> str:
        if case["verdict"] == "benign":
            return "closed by agent"
        if case["verdict"] == "escalate":
            return "needs a person"
        waiting = any(a["status"] == "waiting for approval" for a in case["actions"])
        return "needs approval" if waiting else "contained"

    def investigate(self, alert_id: str) -> dict:
        rule_id, hit = self._hit(alert_id)
        if alert_id not in self.cases:
            case = agent.investigate(rule_id, hit)
            case["events"] = [e.as_dict() for e in hit]
            case["status"] = self._status(case)
            with self.lock:
                if alert_id not in self.cases:
                    self.cases[alert_id] = case
                    self.log.append(f"Investigated '{RULES[rule_id].title}': {case['verdict']}")
                    self.log += [f"Agent: {a['label']} (pre-approved)" for a in case["actions"] if a["level"] == "auto"]
        return self.cases[alert_id]

    def act(self, alert_id: str, action: str, approve: bool) -> dict:
        label, level = agent.POLICY.get(action, ("", ""))
        if level == "never":
            raise Refused(f"'{label}' is not an action anyone can run from here. Evidence is kept.")
        with self.lock:
            case = self.cases.get(alert_id)
            found = next((a for a in case["actions"] if a["name"] == action), None) if case else None
            if not found or found["status"] != "waiting for approval":
                raise Refused("That action is not waiting for approval on this alert.")
            found["status"] = "approved and done" if approve else "rejected by analyst"
            case["status"] = self._status(case)
            self.log.append(f"Analyst {'approved' if approve else 'rejected'}: {label}")
        return case

    def ship(self, rule_id: str, threshold: int) -> dict:
        report = evaluate(rule_id, threshold)
        if not report["can_ship"]:
            why = "a test fails" if not all(c["passed"] for c in report["cases"]) else "it would miss a known attack from this week"
            raise Refused(f"Not shipped: {why}.")
        with self.lock:
            self.deployed[rule_id] = threshold
            self.log.append(f"Shipped rule '{RULES[rule_id].title}' at {threshold} {report['unit']}")
        return report

    def incident(self, alert_id: str) -> dict:
        case = self.cases.get(alert_id)
        if not case or case["verdict"] != "incident":
            raise Refused("Investigate an alert first. Only confirmed incidents get a record.")
        rule_id, hit = self._hit(alert_id)
        actor = hit[0].actor
        timeline = []
        for e in EVENTS:
            if e.actor == actor and (e in hit or e.ip == hit[-1].ip):
                digest = hashlib.sha256(json.dumps(e.as_dict(), sort_keys=True).encode()).hexdigest()[:12]
                timeline.append({"time": e.time, "source": e.source, "action": e.action, "target": e.target, "from": NETWORKS.get(e.ip, e.ip), "evidence_sha256": digest})
        done = [a["label"] for a in case["actions"] if a["status"] in ("done by the agent", "approved and done")]
        open_ = [a["label"] for a in case["actions"] if a["status"] not in ("done by the agent", "approved and done")]
        eradicate, recover = FOLLOW_UP[rule_id]
        contain = ("Done: " + "; ".join(done) + ". " if done else "") + ("Still open: " + "; ".join(open_) + "." if open_ else "All containment steps are done.")
        phases = [
            {"phase": "Detect", "text": f"Rule '{RULES[rule_id].title}' fired {hit[0].time}."},
            {"phase": "Contain", "text": contain},
            {"phase": "Eradicate", "text": eradicate},
            {"phase": "Recover", "text": recover},
        ]
        review = (f"Post-incident review (draft)\n\nWhat happened: {case['summary']}\n\nContainment: {phases[1]['text']}\n\n"
                  f"Next: {eradicate} {recover}\n\nManaged SOC: watch for any further use of the same source address. "
                  "Privacy and legal: decide whether member data was read and whether anyone must be told.")
        return {"title": RULES[rule_id].title, "actor": actor, "timeline": timeline, "phases": phases, "review": review}


FOLLOW_UP = {
    "mfa_fatigue": ("Delete the access key and check for other persistence on the account.", "Move the account to phishing-resistant sign-in, then restore access."),
    "risky_oauth_grant": ("Block the app for the whole company and search for other grants to it.", "Require admin consent for new apps."),
    "database_open_to_internet": ("Review database connection logs for the time the rule was open.", "Merge the Terraform fix and block console edits to security groups."),
    "service_account_new_network": ("Find how the service account secret left the company.", "Restrict the account to its usual network and restart the partner export."),
}
