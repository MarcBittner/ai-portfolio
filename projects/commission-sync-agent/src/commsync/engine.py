"""Webhook intake: signature, idempotency, retry, dead letter, approval and a hash-chained audit log."""

import hashlib
import hmac
import json
import os
import threading

from . import agent, ledger, samples

SECRET = os.environ.get("WEBHOOK_KEY", "demo-only-signing-key").encode()
MAX_ATTEMPTS = 4


def sign(body: bytes) -> str:
    return hmac.new(SECRET, body, hashlib.sha256).hexdigest()


class Audit:
    def __init__(self):
        self.entries: list[dict] = []

    @staticmethod
    def digest(prev: str, actor: str, action: str, detail: str) -> str:
        return hashlib.sha256(json.dumps([prev, actor, action, detail]).encode()).hexdigest()

    def add(self, actor: str, action: str, detail: str) -> None:
        prev = self.entries[-1]["hash"] if self.entries else ""
        self.entries.append({"n": len(self.entries) + 1, "actor": actor, "action": action, "detail": detail,
                             "hash": self.digest(prev, actor, action, detail)})

    def verify(self) -> int | None:
        """Number of the first entry that no longer matches, or None."""
        prev = ""
        for e in self.entries:
            if e["hash"] != self.digest(prev, e["actor"], e["action"], e["detail"]):
                return e["n"]
            prev = e["hash"]
        return None


class Workspace:
    def __init__(self):
        self.seen: set[str] = set()
        self.journal: list[dict] = []
        self.dead: dict[str, dict] = {}
        self.timeline: list[dict] = []
        self.audit = Audit()
        self.lock = threading.Lock()

    def _log(self, eid: str, status: str, detail: str) -> dict:
        row = {"event": eid, "status": status, "detail": detail}
        self.timeline.append(row)
        self.timeline[:] = self.timeline[-200:]
        self.audit.add("integration", status, f"{eid}: {detail}")
        return row

    def deliver(self, body: bytes, signature: str, flaky: int = 0) -> dict:
        if not hmac.compare_digest(sign(body), signature):
            self.audit.add("integration", "refused", "bad webhook signature")
            return {"event": "?", "status": "refused", "detail": "bad webhook signature"}
        msg = json.loads(body)
        eid, deal = str(msg["id"]), msg["deal"]
        with self.lock:
            if eid in self.seen:
                return self._log(eid, "duplicate", "already processed; nothing posted twice")
            if len(self.seen) >= 100:
                return self._log(eid, "refused", "demo workspace is full; press Reset")
            self.seen.add(eid)
            attempts = min(flaky, MAX_ATTEMPTS) + 1
            if attempts > MAX_ATTEMPTS:
                return self._dead(eid, deal, ledger.Rejected("ledger_unavailable", f"503 after {MAX_ATTEMPTS} tries"))
            try:
                lines = ledger.journal(deal)
            except ledger.Rejected as e:
                return self._dead(eid, deal, e)
            except (ValueError, TypeError) as e:
                return self._dead(eid, deal, ledger.Rejected("schema", str(e)))
            self.journal += lines
            waits = "".join(f"503, wait {2 ** i}s; " for i in range(attempts - 1))
            return self._log(eid, "posted", f"{waits}{len(lines)} journal lines")

    def _dead(self, eid: str, deal: dict, error: ledger.Rejected) -> dict:
        self.dead[eid] = {"event": eid, "deal": deal, "error": error, "proposal": None, "state": "open"}
        return self._log(eid, "dead_letter", str(error))

    def replay_samples(self) -> None:
        for ev in samples.EVENTS:
            body = json.dumps({"id": ev["id"], "deal": ev["deal"]}).encode()
            self.deliver(body, sign(body), ev.get("flaky", 0))

    def propose(self, eid: str, use_model: bool, visitor: str = "") -> dict:
        item = self.dead[eid]
        if item["state"] == "posted":
            return item["proposal"]
        out = agent.triage(item["deal"], item["error"], use_model, visitor)
        out["checks"] = agent.gate(item["deal"], item["error"], out["call"])
        out["allowed"] = all(c["ok"] for c in out["checks"])
        with self.lock:
            item["proposal"] = out
            verdict = "passed the gate" if out["allowed"] else "BLOCKED by the gate"
            self.audit.add(out["by"], "proposed", f"{eid}: {out['call']['tool']} {out['call']['args']} {verdict}")
        return out

    def approve(self, eid: str) -> dict:
        with self.lock:
            item = self.dead[eid]
            prop = item["proposal"]
            if item["state"] != "open" or not prop:
                raise PermissionError("nothing waiting for approval")
            if not prop["allowed"]:
                self.audit.add("gate", "refused", f"{eid}: approval of a blocked call")
                raise PermissionError("the gate blocked this call; it cannot be approved")
            if prop["call"]["tool"] == "hold_for_human":
                item["state"] = "held"
                self._log(eid, "held", prop["call"]["args"]["reason"])
                return {"state": "held", "lines": []}
            lines = ledger.journal(*agent.apply(item["deal"], prop["call"]))
            self.journal += lines
            item["state"] = "posted"
            self.audit.add("reviewer", "approved", f"{eid}: {prop['call']['tool']}")
            self._log(eid, "posted", f"replayed after fix, {len(lines)} journal lines")
            return {"state": "posted", "lines": lines}

    def snapshot(self) -> dict:
        debit, credit = (sum(x[k] for x in self.journal) for k in ("debit", "credit"))
        return {
            "timeline": self.timeline,
            "journal": self.journal,
            "totals": {"debit": debit, "credit": credit},
            "dead": [{"event": d["event"], "deal": d["deal"], "code": d["error"].code, "detail": d["error"].detail,
                      "state": d["state"], "proposal": d["proposal"]} for d in self.dead.values()],
            "audit": self.audit.entries[-60:],
            "audit_broken_at": self.audit.verify(),
        }
