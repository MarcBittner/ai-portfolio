"""Tenant state: tickets, approval gate, enforcement switch and a hash-chained audit log."""
from __future__ import annotations

import hashlib
import json
import threading

from device_gate import checks, data, remediate

FIXED_OS = {"macOS": "14.7.1", "Windows": "10.0.22631.4460"}


class GateError(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


def _hash(prev: str, body: dict) -> str:
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()


def verify_chain(entries: list[dict]) -> bool:
    prev = "0" * 64
    for e in entries:
        body = {k: e[k] for k in ("seq", "actor", "action", "subject", "detail")}
        if e["prev"] != prev or e["hash"] != _hash(prev, body):
            return False
        prev = e["hash"]
    return True


class Tenant:
    def __init__(self) -> None:
        self.t = data.tenant()
        self.audit: list[dict] = []
        self.tickets: dict[str, dict] = {}
        self.scanned = False
        self.mode = "audit"
        self.lock = threading.Lock()

    def log(self, actor: str, action: str, subject: str, detail: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        body = {"seq": len(self.audit), "actor": actor, "action": action, "subject": subject, "detail": detail}
        self.audit.append({**body, "prev": prev, "hash": _hash(prev, body)})

    def device(self, did: str) -> dict:
        for d in self.t["devices"]:
            if d["id"] == did:
                return d
        raise GateError(404, "unknown device")

    def run_scan(self, verifier: bool = True) -> list[dict]:
        with self.lock:
            res = checks.scan(self.t, verifier)
            self.scanned = True
            self.log("scanner", "scan", "fleet", f"{len(res)} raw, "
                     f"{sum(r['verdict'] == 'verified' for r in res)} verified (verifier={'on' if verifier else 'off'})")
            if verifier:
                self.open_tickets(res)
            return res

    def open_tickets(self, res: list[dict]) -> None:
        by_dev: dict[str, list[dict]] = {}
        for f in res:
            if f["verdict"] == "verified":
                by_dev.setdefault(f["device"], []).append(f)
        for did, fs in by_dev.items():
            if any(t["device"] == did and t["state"] == "open" for t in self.tickets.values()):
                continue
            t = remediate.build_ticket(self.t, self.device(did), fs, len(self.tickets) + 1)
            self.tickets[t["id"]] = t
            self.log("scanner", "open", t["id"], f"{did} {t['priority']} {len(t['items'])} item(s)")

    def apply_fix(self, d: dict, check: str) -> None:
        if check == "managed":
            d["managed"] = True
            d["encrypted"], d["edr"] = True, "healthy"
        elif check == "encryption":
            d["encrypted"] = True
        elif check == "edr":
            d["edr"] = "healthy"
        elif check == "os":
            d["os"] = FIXED_OS[d["platform"]]
        elif check == "patch":
            d["patch_age"] = 0
        elif check == "checkin":
            d["checkin_days"] = 0

    def decide_ticket(self, tid: str, approver: str, choice: str, change_ref: str) -> dict:
        with self.lock:
            tk = self.tickets.get(tid)
            if not tk:
                raise GateError(404, "unknown ticket")
            if tk["state"] != "open":
                raise GateError(409, f"ticket is already {tk['state']}")
            if approver not in data.APPROVERS:
                raise GateError(403, "approver is not on the change-approver list")
            if approver == tk["owner"]:
                raise GateError(403, "the device owner cannot approve their own remediation")
            if choice not in ("approve", "defer"):
                raise GateError(400, "choice must be approve or defer")
            if tk["sox"] and choice == "approve" and not change_ref.strip():
                raise GateError(400, "SOX-scope ticket needs a change record reference")
            d = self.device(tk["device"])
            apps = data.USERS[tk["owner"]]["apps"]
            before = {a: checks.decide(self.t, tk["owner"], a)["decision"] for a in apps}
            if choice == "approve":
                for i in tk["items"]:
                    self.apply_fix(d, i["check"])
                tk["state"] = "closed"
            else:
                tk["state"] = "deferred"
            after = {a: checks.decide(self.t, tk["owner"], a)["decision"] for a in apps}
            tk["result"] = {"before": before, "after": after, "approver": approver, "change_ref": change_ref}
            self.log(approver, choice, tid, f"{tk['device']} change={change_ref or '-'} "
                     f"{sum(before[a] != after[a] for a in apps)} decision(s) changed")
            return tk

    def simulate_enforcement(self) -> dict:
        rows = checks.matrix(self.t)
        out = {"allow": 0, "step_up": 0, "block": 0}
        for r in rows:
            out[r["decision"]] += 1
        hit = [r for r in rows if r["decision"] != "allow"]
        users = sorted({r["user"] for r in hit})
        return {"total": len(rows), "counts": out, "users_affected": users,
                "sox_blocked": sorted({f"{r['user']}:{r['app']}" for r in rows
                                       if r["decision"] == "block" and data.APPS[r["app"]]["sox"]}),
                "mode": self.mode, "open_tickets": sum(t["state"] == "open" for t in self.tickets.values())}

    def set_mode(self, approver: str, mode: str, change_ref: str) -> dict:
        with self.lock:
            if approver != "it.manager":
                raise GateError(403, "only the IT manager can switch enforcement")
            if mode not in ("audit", "enforce"):
                raise GateError(400, "mode must be audit or enforce")
            if not change_ref.strip():
                raise GateError(400, "a change record reference is required")
            self.mode = mode
            self.log(approver, "mode", "gate", f"{mode} change={change_ref}")
            return self.simulate_enforcement()

    def signin(self, user: str, app: str) -> dict:
        r = checks.decide(self.t, user, app)
        r["enforced"] = self.mode == "enforce"
        r["effective"] = r["decision"] if r["enforced"] else "allow"
        if not r["enforced"] and r["decision"] != "allow":
            r["note"] = "audit mode: would be " + r["decision"].replace("_", " ") + " once enforcement is on"
        return r

    def webhook(self, device: str, state: str) -> dict:
        with self.lock:
            d = self.device(device)
            if state not in ("noncompliant", "compliant"):
                raise GateError(400, "state must be noncompliant or compliant")
            open_t = next((t for t in self.tickets.values() if t["device"] == device and t["state"] == "open"), None)
            if state == "compliant":
                clean = all(s["status"] == "ok" for s in checks.effective_status(self.t, d).values())
                if open_t and clean:
                    open_t["state"] = "closed"
                    self.log("intune-webhook", "close", open_t["id"], f"{device} compliant")
                return {"result": "closed" if open_t and clean else "no-op", "ticket": open_t and open_t["id"]}
            if open_t:
                return {"result": "duplicate", "ticket": open_t["id"]}
            fs = [{**f, **checks.verify(self.t, f)} for f in checks.raw_findings(self.t) if f["device"] == device]
            fs = [f for f in fs if f["verdict"] == "verified"]
            if not fs:
                return {"result": "no verified finding", "ticket": None}
            before = len(self.tickets)
            self.open_tickets(fs)
            return {"result": "opened", "ticket": f"T-{before + 1:03d}"}

    def evidence(self) -> dict:
        body = {"as_of": data.AS_OF, "mode": self.mode, "tickets": list(self.tickets.values()),
                "decisions": checks.matrix(self.t), "audit": self.audit,
                "audit_chain_ok": verify_chain(self.audit)}
        body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        return body
