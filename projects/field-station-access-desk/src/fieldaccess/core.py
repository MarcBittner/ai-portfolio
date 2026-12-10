"""Access that survives a dead link.

The control side signs short-lived grants. A station verifies them with a public key
it already holds, so no network call is needed. Revocations travel only when the link
is up, so two limits bound the damage while it is down: the grant's own expiry, and a
staleness rule that drops the station to read-only.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from . import world


class Refused(Exception):
    pass


def clock(minute: int) -> str:
    h, m = divmod(8 * 60 + minute, 60)
    return f"day {h // 24 + 1}, {h % 24:02d}:{m:02d}"


def _canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def _link(prev: str, entry: dict) -> str:
    return hashlib.sha256(prev.encode() + _canon(entry)).hexdigest()


def verify_chain(entries: list[dict]) -> dict:
    prev = "genesis"
    for e in entries:
        body = {k: v for k, v in e.items() if k != "hash"}
        if _link(prev, body) != e["hash"]:
            return {"ok": False, "broken_at": e["n"], "entries": len(entries)}
        prev = e["hash"]
    return {"ok": True, "broken_at": None, "entries": len(entries)}


def parse_request(text: str) -> dict:
    """Rules only. Claims of authority in the text are never read."""
    low = text.lower()
    station = next(
        (s for s, words in (
            ("ridge-ground-station", ("ridge", "ground station", "ground control")),
            ("valley-radar-trailer", ("radar", "valley")),
            ("basin-sensor-gateway", ("basin", "sensor", "gateway")),
        ) if any(w in low for w in words)),
        None,
    )
    change = re.search(r"\b(restart\w*|push\w*|change|update|fix\w*|reconfigur\w*|config\w*|patch\w*)\b", low)
    ticket = re.search(r"\b(?:FW|WO|INC)-\d+\b", text, re.I)
    hours = re.search(r"(\d+)\s*(?:h\b|hour|hr)", low)
    mins = re.search(r"(\d+)\s*min", low)
    minutes = int(hours.group(1)) * 60 if hours else int(mins.group(1)) if mins else 60
    return {
        "station": station,
        "mode": "change" if change else "read",
        "ticket": ticket.group(0).upper() if ticket else None,
        "minutes": max(1, minutes),
    }


class Station:
    def __init__(self, sid: str, public_key):
        self.id = sid
        self.public_key = public_key
        self.online = True
        self.last_sync = 0
        self.revoked: set[str] = set()
        self.log_len_at_revoke: dict[str, int] = {}
        self.log: list[dict] = []
        self.uploaded = 0

    def record(self, minute: int, kind: str, grant: str, who: str, detail: str) -> None:
        entry = {"n": len(self.log) + 1, "minute": minute, "kind": kind, "grant": grant,
                 "who": who, "detail": detail, "offline": not self.online}
        prev = self.log[-1]["hash"] if self.log else "genesis"
        self.log.append({**entry, "hash": _link(prev, entry)})

    def stale(self, now: int) -> bool:
        return not self.online and now - self.last_sync > world.STALE_AFTER_MINUTES

    def check(self, token: str, action: str, now: int) -> tuple[bool, str, dict]:
        try:
            body, sig = token.split(".")
            raw = base64.urlsafe_b64decode(body)
            self.public_key.verify(base64.urlsafe_b64decode(sig), raw)
            claims = json.loads(raw)
        except (ValueError, InvalidSignature):
            return False, "signature does not verify", {}
        if claims["station"] != self.id:
            return False, "grant was issued for a different station", claims
        if claims["id"] in self.revoked:
            return False, "grant is revoked", claims
        if now >= claims["expires"]:
            return False, "grant has expired", claims
        need = world.ACTIONS.get(action)
        if need is None:
            return False, "unknown action", claims
        if need == "change" and claims["mode"] != "change":
            return False, "grant is read-only", claims
        if need == "change" and self.stale(now):
            hours = world.STALE_AFTER_MINUTES // 60
            return False, f"no revocation update for over {hours} hours: read-only until the link returns", claims
        return True, "signature, station, expiry and revocation list all pass", claims


class System:
    def __init__(self):
        self.key = Ed25519PrivateKey.generate()
        self.now = 0
        self.offboarded: dict[str, int] = {}
        self.requests: dict[str, dict] = {}
        self.grants: dict[str, dict] = {}
        self.revocations: dict[str, int] = {}
        self.alerts: list[dict] = []
        self.audit: list[str] = []
        self.stations = {s: Station(s, self.key.public_key()) for s in world.STATIONS}

    def note(self, text: str) -> None:
        self.audit.append(f"{clock(self.now)}: {text}")

    def ask(self, who: str, text: str) -> dict:
        if who not in world.PEOPLE:
            raise Refused("unknown person")
        f = parse_request(text)
        role = world.PEOPLE[who]["role"]
        ceiling = world.ROLES[role].get(f["station"] or "")
        rules = [
            {"id": "P1", "text": "the person is still employed", "ok": who not in self.offboarded},
            {"id": "P2", "text": "the request names a known field system", "ok": f["station"] is not None},
            {"id": "P3", "text": f"role '{role}' may hold {f['mode']} access there",
             "ok": ceiling == "change" or (ceiling == "read" and f["mode"] == "read")},
            {"id": "P4", "text": "a change names a work ticket",
             "ok": f["mode"] == "read" or f["ticket"] is not None},
        ]
        failed = any(not r["ok"] for r in rules)
        verdict = "denied" if failed else "needs_approval" if f["mode"] == "change" else "allowed"
        rid = f"REQ-{len(self.requests) + 1}"
        req = {"id": rid, "who": who, "text": text, "fields": f, "rules": rules, "verdict": verdict,
               "minutes": min(f["minutes"], world.MAX_MINUTES[f["mode"]]), "grant": None}
        self.requests[rid] = req
        self.note(f"{rid} from {who}: {verdict}")
        if verdict == "allowed":
            self._issue(req, "policy")
        return req

    def approve(self, rid: str, approver: str) -> dict:
        req = self.requests.get(rid)
        if not req or req["verdict"] != "needs_approval":
            raise Refused("there is nothing waiting for approval")
        if approver == req["who"]:
            raise Refused("nobody approves their own access")
        person = world.PEOPLE.get(approver)
        if not person or person["role"] not in world.APPROVERS or approver in self.offboarded:
            raise Refused("only a current field operations lead can approve a change")
        if req["who"] in self.offboarded:
            raise Refused("the requester has been offboarded")
        req["verdict"] = "allowed"
        self._issue(req, approver)
        return req

    def _issue(self, req: dict, approver: str) -> None:
        gid = f"G-{len(self.grants) + 1:03d}"
        claims = {"id": gid, "who": req["who"], "station": req["fields"]["station"],
                  "mode": req["fields"]["mode"], "ticket": req["fields"]["ticket"],
                  "issued": self.now, "expires": self.now + req["minutes"], "approved_by": approver}
        raw = _canon(claims)
        token = ".".join(base64.urlsafe_b64encode(b).decode() for b in (raw, self.key.sign(raw)))
        self.grants[gid] = {**claims, "token": token}
        req["grant"] = gid
        self.note(f"{gid} issued to {req['who']} for {claims['station']} ({claims['mode']}), "
                  f"expires {clock(claims['expires'])}, approved by {approver}")

    def use(self, gid: str, action: str) -> dict:
        g = self.grants.get(gid)
        if not g:
            raise Refused("unknown grant")
        st = self.stations[g["station"]]
        ok, why, _ = st.check(g["token"], action, self.now)
        st.record(self.now, "ran" if ok else "refused", gid, g["who"], f"{action}: {why}")
        if st.online:
            self._upload(st)
        return {"ok": ok, "why": why, "offline": not st.online}

    def offboard(self, who: str) -> dict:
        if who not in world.PEOPLE:
            raise Refused("unknown person")
        if who in self.offboarded:
            raise Refused("already offboarded")
        self.offboarded[who] = self.now
        steps = ["single sign-on account suspended and sessions ended",
                 "removed from the network groups: no new connections"]
        exposure = []
        for gid, g in self.grants.items():
            if g["who"] != who or g["expires"] <= self.now:
                continue
            self.revocations[gid] = self.now
            st = self.stations[g["station"]]
            st.log_len_at_revoke[gid] = len(st.log)
            if st.online:
                self._sync(st)
                steps.append(f"{gid} revoked on {g['station']} now")
                continue
            read_until = g["expires"]
            change_until = min(g["expires"], st.last_sync + world.STALE_AFTER_MINUTES + 1)
            exposure.append({
                "grant": gid, "station": g["station"], "mode": g["mode"],
                "read_until": clock(read_until),
                "change_until": clock(max(self.now, change_until)) if g["mode"] == "change" else None,
            })
            steps.append(f"{gid} queued: {g['station']} is offline and has not heard yet")
        for s in steps:
            self.note(f"offboard {who}: {s}")
        return {"who": who, "steps": steps, "exposure": exposure}

    def set_link(self, sid: str, online: bool) -> None:
        st = self.stations.get(sid)
        if not st:
            raise Refused("unknown station")
        if st.online == online:
            return
        if not online:
            self._sync(st)
        st.online = online
        self.note(f"link to {sid} {'restored' if online else 'lost'}")
        if online:
            self._sync(st)
            self._upload(st)

    def advance(self, minutes: int) -> None:
        self.now += minutes
        for st in self.stations.values():
            if st.online:
                st.last_sync = self.now

    def _sync(self, st: Station) -> None:
        st.revoked |= set(self.revocations)
        st.last_sync = self.now

    def _upload(self, st: Station) -> None:
        check = verify_chain(st.log)
        if not check["ok"]:
            self.alerts.append({"station": st.id, "kind": "log-tampered", "entries": [check["broken_at"]],
                                "text": f"{st.id}: log was edited at entry {check['broken_at']}"})
            return
        late = [e for e in st.log[st.uploaded:]
                if e["kind"] == "ran" and e["grant"] in st.log_len_at_revoke
                and e["n"] > st.log_len_at_revoke[e["grant"]]]
        st.uploaded = len(st.log)
        if late:
            text = (f"{st.id}: {len(late)} action(s) ran under {late[0]['grant']} after "
                    f"{late[0]['who']} was offboarded, while the station was offline")
            self.alerts.append({"station": st.id, "kind": "used-after-offboarding",
                                "entries": [e["n"] for e in late], "text": text})
            self.note(f"ALERT {text}")

    def tamper_check(self, sid: str) -> dict:
        st = self.stations.get(sid)
        if not st or not st.log:
            raise Refused("run an action on the station first")
        edited = [dict(e) for e in st.log]
        edited[0]["detail"] = "read-telemetry: nothing to see here"
        return {"original": verify_chain(st.log), "edited_copy": verify_chain(edited)}

    def mesh_policy(self) -> dict:
        """The network rules that follow from live grants, ready to review as code."""
        live = [g for g in self.grants.values()
                if g["expires"] > self.now and g["id"] not in self.revocations]
        return {
            "default": "deny",
            "accept": [{"src": g["who"], "dst": f"{world.STATIONS[g['station']]['address']}:22",
                        "expires": clock(g["expires"]), "grant": g["id"]} for g in live],
        }
