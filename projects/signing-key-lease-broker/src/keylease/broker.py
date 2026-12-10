"""Leases, signing, the hash-chained log and the revoke drill.

Key material never leaves this module: a service gets a lease and asks the broker to sign.
The clock is simulated so runs are reproducible."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
from pathlib import Path

POLICY = json.loads((Path(__file__).parent / "policy.json").read_text())
FIELDS = ("seq", "t", "actor", "action", "key", "detail")


def entry_hash(prev: str, entry: dict) -> str:
    body = json.dumps({k: entry[k] for k in FIELDS}, sort_keys=True)
    return hashlib.sha256((prev + body).encode()).hexdigest()


def first_bad_entry(log: list[dict], head: str | None = None) -> int | None:
    """Sequence number of the first entry that no longer matches the chain, else None.

    `head` is the last hash as recorded somewhere the log writer cannot edit; without it a
    cut-off tail or a fully re-hashed log would verify."""
    prev = "0" * 64
    for i, e in enumerate(log, 1):
        if e["seq"] != i or e["prev"] != prev or e["hash"] != entry_hash(prev, e):
            return i
        prev = e["hash"]
    if head is not None and prev != head:
        return len(log) + 1
    return None


def decide(service: str, key: str, ttl_s: int, suspended: frozenset[str] = frozenset(),
           policy: dict = POLICY) -> dict:
    s, k = policy["services"].get(service), policy["keys"].get(key)
    if s is None or k is None:
        return {"decision": "deny", "rule": "unknown", "reason": "unknown service or key"}
    if service in suspended:
        return {"decision": "deny", "rule": "quarantine", "reason": f"{service} is quarantined after a revoke"}
    if s["segment"] != k["segment"]:
        return {"decision": "deny", "rule": "segment",
                "reason": f"{key} is only reachable from the {k['segment']} segment; {service} is in {s['segment']}"}
    if s["role"] != k["role"]:
        return {"decision": "deny", "rule": "role", "reason": f"role {s['role']} may not use {key}"}
    granted = max(1, min(ttl_s, k["max_ttl_s"]))
    out = {"decision": "needs_approval" if k["approval"] else "allow",
           "rule": "two-person" if k["approval"] else "least-privilege",
           "ttl_s": granted, "clamped": granted < ttl_s}
    out["reason"] = (f"{key} needs a second person before {service} can use it" if k["approval"]
                     else f"{service} may sign with {key} for {granted} seconds")
    return out


class Broker:
    def __init__(self) -> None:
        self.t = 0
        self.log: list[dict] = []
        self.head = "0" * 64
        self.leases: dict[str, dict] = {}
        self.pending: dict[str, dict] = {}
        self.suspended: set[str] = set()
        self.versions = {k: 1 for k in POLICY["keys"]}
        self._material = {k: os.urandom(32) for k in POLICY["keys"]}
        self.drill: dict | None = None
        self.lock = threading.RLock()

    def _record(self, actor: str, action: str, key: str, detail: str) -> None:
        self.t += 1
        e = {"seq": len(self.log) + 1, "t": self.t, "actor": actor, "action": action,
             "key": key, "detail": detail, "prev": self.head}
        e["hash"] = self.head = entry_hash(self.head, e)
        self.log.append(e)

    def request(self, service: str, key: str, ttl_s: int) -> dict:
        with self.lock:
            d = decide(service, key, ttl_s, frozenset(self.suspended))
            if d["decision"] == "deny":
                self._record(service, "denied", key, f"{d['rule']}: {d['reason']}")
                return d
            if d["decision"] == "needs_approval":
                pid = f"req-{len(self.pending) + 1}"
                self.pending[pid] = {"id": pid, "service": service, "key": key, "ttl_s": d["ttl_s"], "open": True}
                self._record(service, "asked", key, f"{pid} waits for a second person")
                return {**d, "pending": pid}
            return {**d, "lease": self._grant(service, key, d["ttl_s"], None)}

    def approve(self, pid: str, approver: str) -> dict:
        with self.lock:
            p = self.pending.get(pid)
            if not p or not p["open"]:
                return {"ok": False, "reason": "no open request with that id"}
            if approver not in POLICY["approvers"]:
                self._record(approver, "approval-refused", p["key"], "not an approver")
                return {"ok": False, "reason": f"{approver} is not an approver"}
            if approver == POLICY["services"][p["service"]]["owner"]:
                self._record(approver, "approval-refused", p["key"], "owns the requesting service")
                return {"ok": False, "reason": f"{approver} owns {p['service']} and cannot approve it"}
            if p["service"] in self.suspended:
                return {"ok": False, "reason": f"{p['service']} is quarantined"}
            p["open"] = False
            return {"ok": True, "lease": self._grant(p["service"], p["key"], p["ttl_s"], approver)}

    def _grant(self, service: str, key: str, ttl_s: int, approver: str | None) -> dict:
        lid = f"lease-{len(self.leases) + 1}"
        lease = {"id": lid, "service": service, "key": key, "key_version": self.versions[key],
                 "ttl_s": ttl_s, "expires": self.t + ttl_s, "approved_by": approver, "revoked": False}
        self.leases[lid] = lease
        self._record(service, "granted", key,
                     f"{lid}, v{lease['key_version']}, {ttl_s}s" + (f", approved by {approver}" if approver else ""))
        return lease

    def sign(self, lease_id: str, caller: str, payload: str, advance_s: int = 0) -> dict:
        with self.lock:
            self.t += max(0, advance_s)
            lease = self.leases.get(lease_id)
            if not lease:
                self._record(caller, "refused", "-", "no such lease")
                return {"ok": False, "reason": "no such lease"}
            key = lease["key"]
            why = None
            if lease["revoked"]:
                why = "lease revoked"
            elif self.t >= lease["expires"]:
                why = "lease expired"
            elif caller != lease["service"]:
                why = f"lease belongs to {lease['service']}"
            if why:
                self._record(caller, "refused", key, f"{lease_id}: {why}")
                return {"ok": False, "reason": why}
            sig = hmac.new(self._material[key], payload.encode(), hashlib.sha256).hexdigest()
            self._record(caller, "signed", key,
                         f"{lease_id}, v{self.versions[key]}, payload {hashlib.sha256(payload.encode()).hexdigest()[:12]}")
            return {"ok": True, "signature": sig, "key_version": self.versions[key]}

    def live(self) -> list[dict]:
        return [x for x in self.leases.values() if not x["revoked"] and self.t < x["expires"]]

    def revoke_drill(self, service: str = "tx-sender-1") -> dict:
        """Treat one host as compromised: quarantine, revoke, rotate, restore, then prove each step."""
        with self.lock:
            if service not in POLICY["services"]:
                raise KeyError(service)
            self.suspended.discard(service)
            role = POLICY["services"][service]["role"]
            peer = next((n for n, s in POLICY["services"].items()
                         if s["role"] == role and n != service and n not in self.suspended), None)
            keys = [k for k, v in POLICY["keys"].items() if v["role"] == role]
            for k in keys:
                if not any(x["service"] == service and x["key"] == k for x in self.live()):
                    d = decide(service, k, 300)
                    self._grant(service, k, d["ttl_s"], next(
                        (a for a in POLICY["approvers"] if a != POLICY["services"][service]["owner"]), None)
                        if d["decision"] == "needs_approval" else None)
            other = self._bystander(role)
            stolen = [x for x in self.live() if x["service"] == service]
            reached = sorted({x["key"] for x in stolen} | set(keys))
            uses = sum(1 for e in self.log if e["actor"] == service and e["action"] == "signed")

            start = self.t
            self.suspended.add(service)
            self._record("responder", "quarantine", "-", f"{service} treated as compromised (drill)")
            revoked = [x for x in self.leases.values() if x["key"] in reached and not x["revoked"]]
            for x in revoked:
                x["revoked"] = True
            self._record("responder", "revoke", "-", f"{len(revoked)} lease(s) on {', '.join(reached) or 'no key'}")
            for k in reached:
                self.versions[k] += 1
                self._material[k] = os.urandom(32)
                self._record("responder", "rotate", k, f"now v{self.versions[k]}")

            checks = []

            def check(name: str, ok: bool, saw: str) -> None:
                checks.append({"check": name, "ok": ok, "saw": saw})

            if stolen:
                r = self.sign(stolen[0]["id"], service, "attacker transfer")
                check("Stolen lease can no longer sign", not r["ok"], r.get("reason", "it signed"))
            if reached:
                r = self.request(service, reached[0], 300)
                check("Compromised host cannot get a new lease", r["decision"] == "deny", r["reason"])
            if peer and keys:
                r = self.request(peer, keys[0], 300)
                ok = "lease" in r and self.sign(r["lease"]["id"], peer, "health check")["ok"]
                check("Clean host is signing again on the new key", ok,
                      f"{peer} signed with v{self.versions[keys[0]]}" if ok else r["reason"])
            if other:
                r = self.sign(other["id"], other["service"], "webhook delivery")
                check("Unrelated service was not interrupted", r["ok"],
                      f"{other['service']} still signing" if r["ok"] else r["reason"])
            bad = first_bad_entry(self.log, self.head)
            check("Log of the whole drill verifies", bad is None,
                  f"{len(self.log)} entries" if bad is None else f"broken at entry {bad}")
            self.drill = {"service": service, "keys_rotated": reached, "leases_revoked": len(revoked),
                          "signatures_to_review": uses, "peer": peer, "checks": checks,
                          "passed": all(c["ok"] for c in checks), "ticks": self.t - start}
            return self.drill

    def _bystander(self, role: str) -> dict | None:
        for name, s in POLICY["services"].items():
            if s["role"] == role or name in self.suspended:
                continue
            for k, v in POLICY["keys"].items():
                if v["role"] == s["role"] and not v["approval"]:
                    held = next((x for x in self.live() if x["service"] == name and x["key"] == k), None)
                    return held or self._grant(name, k, v["max_ttl_s"], None)
        return None
