"""In-memory ticket store with SLA clock, queue ownership and a hash-chained audit log."""

from __future__ import annotations

import hashlib
import json
from typing import Any

STATES = ("open", "acknowledged", "resolved")
ON_CALL = {"facilities": "facilities on-call lead", "network-telemetry": "network on-call lead",
           "security": "security duty manager"}  # fmt: skip


class Store:
    def __init__(self) -> None:
        self.tickets: dict[str, dict[str, Any]] = {}
        self.audit: list[dict[str, Any]] = []
        self.now = 0
        self.dedup: dict[str, str] = {}

    def _log(self, ticket: str, actor: str, action: str, note: str = "") -> None:
        prev = self.audit[-1]["hash"] if self.audit else "genesis"
        rec = {"n": len(self.audit) + 1, "t": self.now, "ticket": ticket, "actor": actor,
               "action": action, "note": note}  # fmt: skip
        rec["hash"] = hashlib.sha256((prev + json.dumps(rec, sort_keys=True)).encode()).hexdigest()[:16]
        self.audit.append(rec)

    def load(self, incidents: list[dict]) -> None:
        """Idempotent: re-sending a storm never creates a second ticket for the same incident."""
        for inc in incidents:
            if inc["key"] in self.dedup:
                self._merge(self.tickets[self.dedup[inc["key"]]], inc)
                continue
            tid = f"T-{len(self.tickets) + 1:04d}"
            self.dedup[inc["key"]] = tid
            self.tickets[tid] = {"id": tid, "incident": inc, "state": "open", "assignee": None,
                                 "queue": inc["queue"], "created": inc["first_t"], "escalated": False,
                                 "draft": None, "comments": []}  # fmt: skip
            self._log(tid, "system", "created", f"P{inc['priority']} {inc['key']}")
        self.now = max([self.now] + [i["first_t"] for i in incidents])

    def _merge(self, t: dict, inc: dict) -> None:
        have = set(t["incident"]["alarm_ids"])
        new = [i for i in inc["alarm_ids"] if i not in have]
        if new:
            t["incident"] = inc
            self._log(t["id"], "system", "alarms-merged", f"{len(new)} new alarm(s) attached")

    def deadline(self, t: dict) -> int:
        return t["created"] + t["incident"]["sla_min"] * 60

    def view(self, t: dict) -> dict[str, Any]:
        d = self.deadline(t)
        left = d - self.now
        sla = "met" if t["state"] != "open" else ("breached" if left < 0 else "running")
        return {**t, "deadline": d, "sla_left_s": left if t["state"] == "open" else None, "sla": sla}

    def act(self, tid: str, action: str, actor: str = "operator", note: str = "") -> dict[str, Any]:
        t = self.tickets[tid]
        note = note[:200]
        if action == "ack" and t["state"] == "open":
            t["state"] = "acknowledged"
            t["assignee"] = t["assignee"] or actor
        elif action == "assign":
            t["assignee"] = note or actor
        elif action == "comment":
            t["comments"].append({"t": self.now, "who": actor, "text": note})
        elif action == "resolve" and t["state"] != "resolved":
            t["state"] = "resolved"
        else:
            raise ValueError(f"cannot {action} a {t['state']} ticket")
        self._log(tid, actor, action, note)
        return self.view(t)

    def advance(self, minutes: int) -> list[dict]:
        """Move the clock; unacknowledged tickets past their SLA page the queue's on-call lead once."""
        self.now += max(0, min(minutes, 24 * 60)) * 60
        fired = []
        for t in self.tickets.values():
            if t["state"] == "open" and not t["escalated"] and self.now > self.deadline(t):
                t["escalated"] = True
                who = ON_CALL[t["queue"]]
                self._log(t["id"], "system", "escalated", f"SLA of {t['incident']['sla_min']} min passed unacknowledged; paged {who}")
                fired.append({"ticket": t["id"], "paged": who})
        return fired

    def list(self) -> list[dict[str, Any]]:
        order = sorted(self.tickets.values(), key=lambda t: (t["incident"]["priority"], t["created"]))
        return [self.view(t) for t in order]

    def chain_ok(self) -> bool:
        prev = "genesis"
        for r in self.audit:
            body = {k: v for k, v in r.items() if k != "hash"}
            if r["hash"] != hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:16]:
                return False
            prev = r["hash"]
        return True
