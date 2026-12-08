"""Append-only, hash-chained decision log with simulated execution and replay."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from . import identity
from .data import TREASURY_CENTS
from .engine import evaluate
from .policy import Policy, seed_policy

GENESIS = "0" * 64
COUNTED = ("allow", "hold")


def now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _digest(entry: dict[str, Any]) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


class Ledger:
    def __init__(self, clock: Callable[[], str] = now_iso):
        self.clock = clock
        self.policies: list[Policy] = [seed_policy()]
        self.entries: list[dict[str, Any]] = []
        self.balance = TREASURY_CENTS
        self._refs = 0

    @property
    def active(self) -> Policy:
        return self.policies[-1]

    def policy_for(self, version: int) -> Policy:
        return self.policies[version - 1]

    def activate(self, policy: Policy) -> Policy:
        new = policy.model_copy(update={"version": len(self.policies) + 1})
        self.policies.append(new)
        return new

    def _append(self, entry: dict[str, Any]) -> dict[str, Any]:
        entry["seq"] = len(self.entries) + 1
        entry["prev"] = self.entries[-1]["hash"] if self.entries else GENESIS
        entry["hash"] = _digest(entry)
        self.entries.append(entry)
        return entry

    def _execute(self, amount_cents: int) -> str | None:
        if amount_cents > self.balance:
            return None
        self.balance -= amount_cents
        self._refs += 1
        return f"sim-{self._refs:05d}"

    def spent_today(self, agent_id: str, day: str) -> int:
        return sum(
            e["intent"]["amount_cents"] for e in self.entries
            if e["kind"] == "intent" and e["intent"]["agent_id"] == agent_id
            and e["intent"]["ts"][:10] == day and e["evaluation"]["verdict"] in COUNTED
        )

    def submit(self, intent: dict[str, Any], signature: str) -> dict[str, Any]:
        policy = self.active
        sig_ok = identity.verify(intent, signature)
        spent = self.spent_today(intent.get("agent_id", ""), str(intent.get("ts", ""))[:10]) if sig_ok else 0
        ev = evaluate(intent, sig_ok, policy, spent)
        execution = {"status": "blocked", "ref": None}
        if ev["verdict"] == "allow":
            ref = self._execute(intent["amount_cents"])
            execution = {"status": "executed", "ref": ref} if ref else {"status": "failed", "ref": None}
        elif ev["verdict"] == "hold":
            execution = {"status": "pending_approval", "ref": None}
        return self._append({
            "kind": "intent", "intent": intent, "signature": signature,
            "policy_version": policy.version, "policy_hash": policy.digest(),
            "evaluation": ev, "execution": execution,
        })

    def status_of(self, seq: int) -> dict[str, Any]:
        e = self.entries[seq - 1]
        status = dict(e["execution"])
        for a in self.entries:
            if a["kind"] == "approval" and a["ref_seq"] == seq:
                status = a["execution"]
        return status

    def decide(self, seq: int, approve: bool, who: str = "human reviewer") -> dict[str, Any]:
        if not 1 <= seq <= len(self.entries) or self.entries[seq - 1]["kind"] != "intent":
            raise KeyError(seq)
        if self.status_of(seq)["status"] != "pending_approval":
            raise ValueError("not waiting for approval")
        e = self.entries[seq - 1]
        if approve:
            ref = self._execute(e["intent"]["amount_cents"])
            execution = {"status": "executed", "ref": ref} if ref else {"status": "failed", "ref": None}
        else:
            execution = {"status": "rejected", "ref": None}
        return self._append({"kind": "approval", "ref_seq": seq, "by": who, "ts": self.clock(),
                             "decision": "approved" if approve else "rejected", "execution": execution})

    def verify_chain(self) -> dict[str, Any]:
        prev = GENESIS
        for e in self.entries:
            if e["prev"] != prev or e["hash"] != _digest(e):
                return {"ok": False, "broken_at": e["seq"], "checked": e["seq"]}
            prev = e["hash"]
        return {"ok": True, "broken_at": None, "checked": len(self.entries)}

    def replay(self, candidate: Policy | None = None) -> dict[str, Any]:
        """Re-evaluate every logged intent. Without a candidate each uses the policy version it ran under
        and must reproduce the recorded verdict; with one it is a what-if."""
        counted: list[tuple[str, str, int]] = []
        rows = []
        for e in self.entries:
            if e["kind"] != "intent":
                continue
            i = e["intent"]
            policy = candidate or self.policy_for(e["policy_version"])
            day = i["ts"][:10]
            spent = sum(c for a, d, c in counted if a == i["agent_id"] and d == day)
            ev = evaluate(i, identity.verify(i, e["signature"]), policy, spent)
            if ev["verdict"] in COUNTED:
                counted.append((i["agent_id"], day, i["amount_cents"]))
            rows.append({"seq": e["seq"], "recorded": e["evaluation"]["verdict"], "replayed": ev["verdict"],
                         "reason": ev["reason"], "changed": ev["verdict"] != e["evaluation"]["verdict"],
                         "agent_id": i["agent_id"], "counterparty": i["counterparty"], "amount_cents": i["amount_cents"]})
        changed = sum(r["changed"] for r in rows)
        return {"mode": "what-if" if candidate else "reproduce", "total": len(rows), "changed": changed,
                "matched": len(rows) - changed, "rows": rows}

    def tamper(self, seq: int) -> None:
        self.entries[seq - 1]["intent"]["amount_cents"] += 100
