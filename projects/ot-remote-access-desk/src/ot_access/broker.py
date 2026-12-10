"""Policy, sessions, command checks and the hash-chained session record. No model here."""
from __future__ import annotations

import hashlib
import json
import secrets
import threading
from copy import deepcopy

from . import world


def decide(who: str, f: dict) -> dict:
    """Returns allow / needs_approval / deny with every rule that was checked."""
    person = world.PEOPLE.get(who)
    device = world.DEVICES.get(f.get("device") or "")
    ticket = world.TICKETS.get(f.get("ticket") or "")
    rules = []

    def rule(rid: str, ok: bool, text: str) -> bool:
        rules.append({"id": rid, "ok": ok, "text": text})
        return ok

    ok = rule("D1", device is not None, "the request names one device on this site")
    ok &= rule("P1", bool(person and device and f["device"] in person["devices"]),
               "the person is assigned to this device")
    ok &= rule("T1", bool(ticket and ticket["open"] and ticket["device"] == f.get("device")),
               "an open work order covers this device")
    ok &= rule("S1", not (device and device["safety"] and f["mode"] == "write"),
               "no remote writes to the safety system, whoever asks")
    cap = world.MAX_MINUTES[f["mode"]]
    minutes = max(1, min(int(f.get("minutes") or 30), cap))
    if not ok:
        return {"verdict": "deny", "rules": rules, "minutes": 0}
    needs = f["mode"] == "write" or person["kind"] == "vendor"
    rule("A1", not needs, "read by staff runs without approval; writes and vendor access need the shift operator")
    return {"verdict": "needs_approval" if needs else "allow", "rules": rules, "minutes": minutes}


class Broker:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.now = 0
            self.requests: dict[str, dict] = {}
            self.registers = {d: deepcopy(v["registers"]) for d, v in world.DEVICES.items()}
            self.record: list[dict] = []

    def log(self, kind: str, rid: str, detail: str) -> None:
        prev = self.record[-1]["hash"] if self.record else "0" * 64
        entry = {"n": len(self.record) + 1, "minute": self.now, "kind": kind, "request": rid,
                 "detail": detail, "prev": prev}
        entry["hash"] = _digest(entry)
        self.record.append(entry)

    def request(self, who: str, text: str, parsed: dict) -> dict:
        with self.lock:
            if len(self.requests) >= 40:
                self.reset()
            f = parsed["fields"]
            d = decide(who, f)
            rid = "R-" + secrets.token_hex(3)
            r = {"id": rid, "who": who, "text": text, "fields": f, "parsed_by": parsed["by"],
                 "decision": d, "state": {"allow": "active", "deny": "denied",
                                          "needs_approval": "waiting"}[d["verdict"]],
                 "approved_by": None, "expires": self.now + d["minutes"] if d["verdict"] == "allow" else None}
            self.requests[rid] = r
            failed = ",".join(x["id"] for x in d["rules"] if not x["ok"])
            self.log("request", rid, f"{who}: {f['mode']} {f['device']} -> {d['verdict']}"
                     + (f" ({failed})" if failed else ""))
            return r

    def approve(self, rid: str, approver: str) -> dict:
        with self.lock:
            r = self.requests[rid]
            if r["state"] != "waiting":
                raise ValueError("this request is not waiting for approval")
            if approver == r["who"]:
                self.log("refused", rid, f"{approver} tried to approve their own request")
                raise ValueError("you cannot approve your own request")
            if world.PEOPLE.get(approver, {}).get("kind") != "operator":
                self.log("refused", rid, f"{approver} is not the shift operator")
                raise ValueError("only the shift operator can approve")
            r.update(state="active", approved_by=approver, expires=self.now + r["decision"]["minutes"])
            self.log("approved", rid, f"by {approver} for {r['decision']['minutes']} minutes")
            return r

    def command(self, rid: str, device: str, register: str, value: float | None) -> dict:
        with self.lock:
            r = self.requests[rid]
            reg = self.registers.get(device, {}).get(register)
            what = f"read {device}.{register}" if value is None else f"write {device}.{register}={value:g}"
            why = None
            if r["state"] != "active":
                why = f"session is {r['state']}"
            elif self.now >= r["expires"]:
                r["state"] = "expired"
                why = "session expired"
            elif device != r["fields"]["device"]:
                why = "session is for a different device"
            elif reg is None:
                why = "unknown register"
            elif value is not None and r["fields"]["mode"] != "write":
                why = "session is read only"
            elif value is not None and not reg["writable"]:
                why = "register is a sensor reading"
            elif value is not None and not reg["min"] <= value <= reg["max"]:
                why = f"outside the safe range {reg['min']} to {reg['max']}"
            if why:
                self.log("blocked", rid, f"{what}: {why}")
                return {"ok": False, "command": what, "reason": why}
            if value is not None:
                reg["value"] = value
            self.log("command", rid, f"{what}: ok, value {reg['value']}")
            return {"ok": True, "command": what, "value": reg["value"]}

    def end(self, rid: str, by: str) -> dict:
        with self.lock:
            r = self.requests[rid]
            if r["state"] in ("active", "waiting"):
                r["state"] = "ended"
                self.log("ended", rid, f"session cut by {by}")
            return r

    def advance(self, minutes: int) -> None:
        with self.lock:
            self.now += minutes
            for r in self.requests.values():
                if r["state"] == "active" and self.now >= r["expires"]:
                    r["state"] = "expired"
                    self.log("expired", r["id"], "time limit reached")


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def verify(record: list[dict]) -> dict:
    prev = "0" * 64
    for e in record:
        if e["prev"] != prev or _digest(e) != e["hash"]:
            return {"ok": False, "broken_at": e["n"], "entries": len(record)}
        prev = e["hash"]
    return {"ok": True, "broken_at": None, "entries": len(record)}
