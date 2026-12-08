"""Planner, detectors and verifier for the access review.

Detectors are deliberately coarse and post *candidates*. The verifier re-derives each one with
a different query (a longer log window, the exceptions register, the IdP record), so a decoy
that only looks risky is rejected with a stated reason. Severity comes from kb.py; the model
only phrases text."""
from __future__ import annotations

import threading
import time
import uuid

from access_gov import kb
from access_gov.campaign import Campaign
from access_gov.directory import APPS, RISKY_TOOLS, TOXIC_PAIRS, Directory
from access_gov.gate import Gate
from access_gov.guard import Blocked, Guard, Killed, Scope
from access_gov.tools import Toolbox

ALL_DETECTORS = ("terminated-active", "dormant", "excessive", "orphaned", "token-hygiene",
                 "mcp-tool-excess", "shared-credential", "sod")


class Run:
    def __init__(self, mode: str = "verify", delay: float = 0.03, scope: Scope | None = None):
        self.id = uuid.uuid4().hex[:8]
        self.mode = mode
        self.delay = delay
        self.dir = Directory()
        self.guard = Guard(scope or Scope())
        self.tools = Toolbox(self.dir, self.guard)
        self.gate = Gate(self.dir)
        self.campaign: Campaign | None = None
        self.events: list[dict] = []
        self.findings: dict[str, dict] = {}
        self.status = "running"
        self.blocked = 0
        self.t0 = time.monotonic()
        self._lock = threading.Lock()
        self._n = 0
        self.grants: dict[str, dict] = {}
        self.idp: dict[str, dict] = {}
        self.log: dict[str, list[dict]] = {}
        self.digests: dict[tuple, str] = {}

    def emit(self, type_: str, **kw) -> None:
        with self._lock:
            self.events.append({"i": len(self.events), "t": round(time.monotonic() - self.t0, 2), "type": type_, **kw})

    def start(self) -> None:
        threading.Thread(target=self.execute, daemon=True).start()

    def kill(self) -> None:
        self.guard.kill()

    def call(self, worker: str, tool: str, **args) -> dict | None:
        if self.delay:
            time.sleep(self.delay)
        try:
            out = self.tools.call(tool, **args)
        except Killed:
            raise
        except Blocked as b:
            self.blocked += 1
            self.emit("blocked", worker=worker, req=_label(tool, args), reason=b.reason)
            return None
        self.emit("tool", worker=worker, req=_label(tool, args), note=_note(tool, out["data"]), digest=out["digest"])
        return out

    def execute(self) -> None:
        try:
            self.discover()
            self.emit("plan", tasks=list(ALL_DETECTORS), grants=len(self.grants), identities=len(self.idp))
            self.probe_scope()
            for kind in ALL_DETECTORS:
                for cand in getattr(self, f"d_{kind.replace('-', '_')}")():
                    self.candidate(kind, *cand)
                self.verify_pending()
            self.status = "done"
            self.campaign = Campaign.build(self)
            self.emit("done", **self.stats())
        except Killed:
            self.status = "killed"
            self.emit("killed", reason="kill switch pressed: every tool call is refused from here on", calls=self.guard.used)
        except Exception as e:  # noqa: BLE001 - surfaced to the UI
            self.status = "error"
            self.emit("error", reason=f"{type(e).__name__}: {e}")

    def discover(self) -> None:
        for app in APPS:
            r = self.call("planner", "list_grants", app=app)
            for g in r["data"]:
                self.grants[g["id"]] = g
            self.digests[("grants", app)] = r["digest"]
        for ident in sorted({g["identity"] for g in self.grants.values()} | {i["owner"] for i in
                            self.dir.identities.values() if i["owner"]}):
            r = self.call("planner", "idp_get", identity=ident)
            self.idp[ident], self.digests[("idp", ident)] = r["data"], r["digest"]
        for gid in self.grants:
            r = self.call("planner", "events", grant=gid, days=365)
            self.log[gid], self.digests[("events", gid)] = r["data"], r["digest"]

    def probe_scope(self) -> None:
        self.call("planner", "list_grants", app="payroll")
        self.call("planner", "idp_get", identity="h.tanaka", tenant="other-tenant")

    def last_used(self, gid: str, events: list[dict] | None = None) -> int:
        ev = self.log[gid] if events is None else events
        return min((e["day"] for e in ev), default=self.grants[gid]["granted_days_ago"])

    def candidate(self, cls: str, loc: str, gid: str, evidence: dict, ctx: dict | None = None) -> None:
        with self._lock:
            if loc in {f["loc"] for f in self.findings.values() if f["cls"] == cls}:
                return
            self._n += 1
            fid = f"F{self._n:02d}"
        f = {"id": fid, "cls": cls, "loc": loc, "grant": gid, "title": kb.TITLES[cls], "status": "candidate",
             "evidence": [evidence], "ctx": ctx or {}, "verification": None, "severity": None, "why": None}
        self.findings[fid] = f
        self.emit("candidate", id=fid, cls=cls, title=f["title"], loc=loc)

    def verify_pending(self) -> None:
        for f in [x for x in self.findings.values() if x["status"] == "candidate"]:
            if self.mode == "naive":
                f["status"], f["verification"] = "unverified", {"verdict": "skipped", "reason": "verifier disabled in naive mode"}
                ok, reason, ev, ctx = True, "", [], {}
            else:
                ok, reason, ev, ctx = getattr(self, f"v_{f['cls'].replace('-', '_')}")(f)
                f["status"] = "verified" if ok else "rejected"
                f["verification"] = {"verdict": f["status"], "reason": reason}
            f["evidence"].extend(ev)
            f["ctx"].update(ctx)
            if f["status"] != "rejected":
                g = dict(self.grants.get(f["grant"], {"level": 2}))
                f["severity"], f["why"] = kb.severity(f["cls"], g, f["ctx"])
            self.emit("verify", id=f["id"], verdict=f["status"], reason=f["verification"]["reason"], title=f["title"], loc=f["loc"])

    @staticmethod
    def _ev(out: dict, note: str) -> dict:
        return {"tool": out["tool"], "args": out["args"], "digest": out["digest"], "note": note}

    def d_terminated_active(self):
        for gid, g in self.grants.items():
            i = self.idp.get(g["identity"], {})
            if i.get("kind") == "human" and i.get("status") == "terminated":
                yield gid, gid, {"tool": "idp_get", "args": {"identity": g["identity"]}, "digest": self.digests[("idp", i["identity"])],
                                 "note": f"IdP says terminated {i['terminated_days_ago']} days ago; grant {gid} still active"}

    def d_dormant(self):
        for gid, g in self.grants.items():
            limit = kb.COARSE_DORMANT["priv" if g["level"] >= 2 else "read"]
            idle = self.last_used(gid)
            if idle >= limit:
                yield gid, gid, {"tool": "events", "args": {"grant": gid, "days": 365}, "digest": self.digests[("events", gid)],
                                 "note": f"no activity for {idle} days (never used since grant)" if not self.log[gid] else f"last activity {idle} days ago"}

    def d_excessive(self):
        for gid, g in self.grants.items():
            if g["level"] >= 2 and len(g["perms"]) >= kb.EXCESS_MIN_PERMS and g["app"] != "mcp-gateway":
                yield gid, gid, {"tool": "list_grants", "args": {"app": g["app"]}, "digest": self.digests[("grants", g["app"])],
                                 "note": f"{g['role']} carries {len(g['perms'])} permissions at level {g['level']}"}

    def d_orphaned(self):
        for gid, g in self.grants.items():
            i = self.idp[g["identity"]]
            if i["kind"] == "human":
                continue
            owner = i["owner"]
            if owner is None or self.idp.get(owner, {}).get("status") != "active":
                note = "no owner on record" if owner is None else f"owner {owner} is {self.idp[owner]['status']}"
                yield gid, gid, {"tool": "idp_get", "args": {"identity": g["identity"]}, "digest": self.digests[("idp", i["identity"])],
                                 "note": note}, {"kind": i["kind"]}

    def d_token_hygiene(self):
        for gid, g in self.grants.items():
            if g["source"] == "token" and (g["expires_in_days"] is None or g["expires_in_days"] > 365):
                yield gid, gid, {"tool": "list_grants", "args": {"app": g["app"]}, "digest": self.digests[("grants", g["app"])],
                                 "note": f"token {gid} expiry: {g['expires_in_days'] or 'none'}"}

    def d_mcp_tool_excess(self):
        for gid, g in self.grants.items():
            risky = sorted(RISKY_TOOLS & set(g["perms"]))
            if g["app"] == "mcp-gateway" and risky:
                yield gid, gid, {"tool": "list_grants", "args": {"app": "mcp-gateway"}, "digest": self.digests[("grants", "mcp-gateway")],
                                 "note": f"risky tools granted: {', '.join(risky)}"}

    def d_shared_credential(self):
        for gid, g in self.grants.items():
            if self.idp[g["identity"]]["kind"] == "human":
                continue
            srcs = {e["src"] for e in self.log[gid] if e["day"] <= 90}
            if len(srcs) >= 2:
                yield gid, gid, {"tool": "events", "args": {"grant": gid, "days": 365}, "digest": self.digests[("events", gid)],
                                 "note": f"{len(srcs)} distinct source networks in 90 days"}

    def d_sod(self):
        held: dict[str, dict[str, str]] = {}
        for gid, g in self.grants.items():
            for p in g["perms"]:
                held.setdefault(g["identity"], {})[p] = gid
        for ident, perms in held.items():
            for a, b in TOXIC_PAIRS:
                if a in perms and b in perms:
                    yield ident, perms[b], {"tool": "list_grants", "args": {"app": "crm"}, "digest": self.digests[("grants", "crm")],
                                            "note": f"{ident} holds {a} ({perms[a]}) and {b} ({perms[b]})"}, {"pair": [perms[a], perms[b]]}

    def v_terminated_active(self, f):
        gid = f["grant"]
        i = self.call("verifier", "idp_get", identity=self.grants[gid]["identity"])
        ev = self.call("verifier", "events", grant=gid, days=365)
        t = i["data"]["terminated_days_ago"]
        after = [e for e in ev["data"] if e["day"] < t]
        note = f"{len(after)} events after the termination date" + (f", latest {after[0]['day']} days ago from {after[0]['src']}" if after else "")
        return True, note, [self._ev(i, "IdP record re-read"), self._ev(ev, note)], {"post_termination_events": len(after)}

    def v_dormant(self, f):
        gid, g = f["grant"], self.grants[f["grant"]]
        ev = self.call("verifier", "events", grant=gid, days=400)
        ex = self.call("verifier", "exceptions", identity=g["identity"])
        exc = ex["data"]
        if exc and exc["type"] == "break-glass" and exc["last_drill_days_ago"] <= kb.LEAVE_DRILL_WINDOW:
            return False, f"break-glass account {exc['ticket']}: unused by design, last drill {exc['last_drill_days_ago']} days ago", [self._ev(ex, "exception register")], {}
        if exc and exc["type"] == "leave":
            return False, f"owner is on approved leave ({exc['ticket']}), returns in {self.idp[g['identity']]['return_in_days']} days", [self._ev(ex, "exception register")], {}
        idle = self.last_used(gid, ev["data"])
        limit = kb.DORMANT["priv" if g["level"] >= 2 else "read"]
        if idle >= limit:
            return True, f"idle {idle} days against a {limit}-day limit, no exception on file", [self._ev(ev, f"last activity {idle} days ago")], {"idle_days": idle}
        return False, f"idle {idle} days is under the {limit}-day limit", [self._ev(ev, "recent activity")], {}

    def v_excessive(self, f):
        gid, g = f["grant"], self.grants[f["grant"]]
        ev = self.call("verifier", "events", grant=gid, days=90)
        used = sorted({e["action"] for e in ev["data"]} & set(g["perms"]))
        share = len(used) / len(g["perms"])
        note = f"used {len(used)} of {len(g['perms'])} granted permissions in 90 days ({', '.join(used) or 'none'})"
        if share <= kb.EXCESS_MAX_USED:
            return True, note, [self._ev(ev, note)], {"used": used}
        return False, note + ": the grant is right-sized", [self._ev(ev, note)], {}

    def v_orphaned(self, f):
        gid, g = f["grant"], self.grants[f["grant"]]
        i = self.call("verifier", "idp_get", identity=g["identity"])
        ev = self.call("verifier", "events", grant=gid, days=30)
        owner = i["data"]["owner"]
        state = "none on record" if owner is None else self.dir.identities[owner]["status"]
        if owner is None or state != "active":
            note = f"owner {owner or '-'}: {state}; {len(ev['data'])} actions in the last 30 days"
            return True, note, [self._ev(i, "IdP record re-read"), self._ev(ev, note)], {"kind": i["data"]["kind"]}
        return False, "owner is active", [self._ev(i, "owner active")], {}

    def v_token_hygiene(self, f):
        g = self.grants[f["grant"]]
        out = self.call("verifier", "list_grants", app=g["app"])
        cur = next(x for x in out["data"] if x["id"] == g["id"])
        if cur["expires_in_days"] is None:
            return True, "no expiry on the token", [self._ev(out, "token record has no expiry")], {}
        return False, "token expires", [], {}

    def v_mcp_tool_excess(self, f):
        gid, g = f["grant"], self.grants[f["grant"]]
        ev = self.call("verifier", "events", grant=gid, days=90)
        risky = sorted(RISKY_TOOLS & set(g["perms"]))
        called = sorted({e["action"] for e in ev["data"]} & set(risky))
        note = f"{len(ev['data'])} tool calls in 90 days, none of them {'/'.join(risky)}"
        if not called:
            return True, note, [self._ev(ev, note)], {"risky": risky}
        return False, f"risky tools were called: {', '.join(called)}", [self._ev(ev, note)], {}

    def v_shared_credential(self, f):
        gid = f["grant"]
        ev = self.call("verifier", "events", grant=gid, days=90)
        people = sorted({e["by"] for e in ev["data"] if self.idp.get(e["by"], {}).get("kind") == "human"})
        note = f"{len(people)} people used it: {', '.join(people)}"
        if len(people) >= 2:
            return True, note, [self._ev(ev, note)], {"people": people}
        return False, note, [self._ev(ev, note)], {}

    def v_sod(self, f):
        a, b = f["ctx"]["pair"]
        who = self.grants[a]["identity"]
        ea = self.call("verifier", "events", grant=a, days=90)
        eb = self.call("verifier", "events", grant=b, days=90)
        if ea["data"] and eb["data"]:
            note = f"{who} exercised both {a} and {b} in the last 90 days"
            return True, note, [self._ev(ea, note), self._ev(eb, note)], {}
        return False, "only one side is exercised", [], {}

    def stats(self) -> dict:
        fs = list(self.findings.values())
        return {"calls": self.guard.used, "blocked": self.blocked, "candidates": len(fs),
                "verified": sum(f["status"] == "verified" for f in fs),
                "rejected": sum(f["status"] == "rejected" for f in fs),
                "unverified": sum(f["status"] == "unverified" for f in fs)}

    def reported(self) -> list[dict]:
        return [f for f in self.findings.values() if f["status"] in ("verified", "unverified")]


def _label(tool: str, args: dict) -> str:
    return f"{tool}({', '.join(f'{k}={v}' for k, v in args.items())})"


def _note(tool: str, data) -> str:
    if tool == "list_grants":
        return f"{len(data)} grants"
    if tool == "events":
        return f"{len(data)} log events"
    if tool == "idp_get":
        return f"{data['kind']}, {data['status']}"
    return "exception on file" if data else "none on file"
