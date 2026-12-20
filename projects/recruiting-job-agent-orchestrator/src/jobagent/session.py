"""One search session: findings, approval, specialist-agent runs, memory, event log, autonomy and a hash-chained audit."""

from __future__ import annotations

import copy
import hashlib
import json
import time
from collections import OrderedDict

from . import engine


class SessionError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def fid(f: dict) -> str:
    return f"{f['rule']}:{f['subject']}"


class Session:
    def __init__(self, state: dict, source: str):
        self.state = copy.deepcopy(state)
        self.source = source
        self.status: dict[str, str] = {}
        self.audit: list[dict] = []
        self.events: list[dict] = []
        self.effects: set[str] = set()
        self.levels = {a: 1 for a in engine.AGENTS}
        self.track = {a: {"ok": 0, "rejected": 0} for a in engine.AGENTS}
        self.flaky = bool(state.get("flaky"))
        self.explains = 0

    def findings(self) -> list[dict]:
        return engine.check(self.state)

    def get(self, pid: str) -> dict:
        for f in self.findings():
            if fid(f) == pid:
                return f
        raise SessionError("no such open finding", 404)

    def _key(self, f: dict) -> str:
        return f"{fid(f)}|{f['strategy']}"

    def _log(self, action: str, key: str, who: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        entry = {"n": len(self.audit) + 1, "action": action, "id": key, "who": who, "at": int(time.time())}
        entry["hash"] = hashlib.sha256((prev + json.dumps(entry, sort_keys=True)).encode()).hexdigest()
        self.audit.append(entry)

    def _event(self, topic: str, agent: str, detail: str) -> None:
        self.events.append({"n": len(self.events) + 1, "topic": topic, "agent": agent, "detail": detail})

    def _remember(self, f: dict, result: str, note: str, by: str) -> None:
        self.state["memory"].append(
            {"agent": f["agent"], "strategy": f["strategy"], "result": result, "note": engine.redact(note), "by": by}
        )
        self._event("memory.write", f["agent"], f"{f['strategy']}: {result}")

    def approve(self, pid: str, who: str) -> dict:
        f = self.get(pid)
        if f["blocked"]:
            raise SessionError(f"blocked: {f['blocked']}", 409)
        if not who.strip():
            raise SessionError("an approver name is required", 422)
        self.status[self._key(f)] = "approved"
        self._log("approve", self._key(f), engine.redact(who.strip())[:80])
        return self.public(f)

    def reject(self, pid: str, who: str, note: str = "") -> dict:
        f = self.get(pid)
        if f["blocked"]:
            raise SessionError(f"blocked: {f['blocked']}", 409)
        self.status[self._key(f)] = "rejected"
        self.track[f["agent"]]["rejected"] += 1
        self._log("reject", self._key(f), engine.redact(who.strip() or "anonymous")[:80])
        self._remember(f, "rejected", note or "rejected by a recruiter", "recruiter")
        return self.public(f)

    def _auto(self, f: dict) -> bool:
        return not f["external"] and self.levels[f["agent"]] >= 2

    def apply(self, pid: str) -> dict:
        f = self.get(pid)
        if f["blocked"]:
            raise SessionError(f"blocked: {f['blocked']}", 409)
        key = self._key(f)
        auto = self._auto(f)
        if not auto and self.status.get(key) != "approved":
            raise SessionError("approval required before this agent acts", 409)
        agent, strategy = f["agent"], f["strategy"]
        self._event("plan.accepted", "job-agent", f"{pid} -> {agent}:{strategy}")
        self._event("agent.start", agent, f"context: {len(f['context'])} memory entries")
        if self.flaky and agent == "scheduling":
            self.flaky = False
            self._event("tool.error", agent, "calendar API timeout")
            self._event("retry", agent, f"same idempotency key {key}")
        if key in self.effects:
            self._event("effect.suppressed", agent, "already applied under this key")
        else:
            self.effects.add(key)
            self.state = engine.simulate(self.state, agent, strategy)
            self._event("tool.ok", agent, f"{strategy} done")
        cleared = pid not in {fid(x) for x in self.findings()}
        self._event("verify", "job-agent", "finding cleared" if cleared else "finding still open")
        self._log("apply (simulated)" if not auto else "auto-run (simulated)", key, "system" if auto else "agent")
        if not auto:
            self.track[agent]["ok"] += 1
        self._remember(f, "worked" if cleared else "failed", "cleared the finding" if cleared else "finding still open", "agent")
        return {"applied": pid, "cleared": cleared}

    def promote(self, agent: str) -> dict:
        if agent not in engine.AGENTS:
            raise SessionError("unknown agent", 404)
        t = self.track[agent]
        if self.levels[agent] >= 2:
            raise SessionError("already at the highest level", 409)
        if t["ok"] < engine.PROMOTE_AFTER or t["rejected"]:
            raise SessionError(
                f"needs {engine.PROMOTE_AFTER} approved runs and no rejections; has {t['ok']} runs, {t['rejected']} rejections", 409
            )
        self.levels[agent] = 2
        self._log("promote to level 2", agent, "recruiter")
        self._event("autonomy.change", agent, "level 2")
        return {"agent": agent, "level": 2}

    def public(self, f: dict) -> dict:
        key = self._key(f)
        status = self.status.get(key, "open")
        if self._auto(f) and status == "open":
            status = "auto-eligible"
        return {**f, "id": fid(f), "status": status}

    def snapshot(self) -> dict:
        fs = sorted(self.findings(), key=lambda f: (-f["priority"], fid(f)))
        return {
            "source": self.source,
            "state": {k: self.state[k] for k in ("search", "target", "funnel", "waiting")},
            "row": engine.summary_row(self.state),
            "columns": engine.COLUMNS,
            "findings": [self.public(f) for f in fs],
            "memory": self.state["memory"],
            "events": self.events,
            "audit": self.audit,
            "agents": {
                a: {"label": engine.AGENTS[a]["label"], "level": self.levels[a], "rule": engine.LEVELS[self.levels[a]], **self.track[a]}
                for a in engine.AGENTS
            },
        }


class Store:
    def __init__(self, cap: int = 200):
        self._items: OrderedDict[str, Session] = OrderedDict()
        self.cap = cap

    def put(self, sid: str, s: Session) -> None:
        self._items[sid] = s
        self._items.move_to_end(sid)
        while len(self._items) > self.cap:
            self._items.popitem(last=False)

    def get(self, sid: str) -> Session:
        if sid not in self._items:
            raise SessionError("unknown session: analyze first", 404)
        self._items.move_to_end(sid)
        return self._items[sid]
