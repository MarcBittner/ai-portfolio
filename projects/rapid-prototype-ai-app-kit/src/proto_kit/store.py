"""Per-session workspaces: permissions, audit log, one-step undo."""

from __future__ import annotations

import copy
import time
from collections import OrderedDict

from .data import USERS, WORKSPACES
from .decide import analyze

MAX_SESSIONS = 200
MAX_EDIT = 700
MAX_BRIEF = 1500


class Denied(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status = status


class Workspace:
    def __init__(self, wid: str):
        spec = WORKSPACES[wid]
        self.id = wid
        self.client = spec["client"]
        self.brief = spec["brief"]
        self.audit: list[dict] = []
        self.undo_stack: list[dict] = []
        self.suggestions: list[dict] = []
        self.load(analyze(self.brief))
        self.log("system", "preload", "workspace", detail="sample workspace generated from the brief")

    def load(self, a: dict) -> None:
        self.adrs = {x["id"]: x for x in a["adrs"]}
        self.risks = a["risks"]
        self.checklist = a["checklist"]
        self.plan = a["plan"]
        self.starter = a["starter"]
        self.facts = a["facts"]
        self.stack = a["stack"]

    def snapshot(self) -> dict:
        return copy.deepcopy({k: getattr(self, k) for k in
                              ("brief", "adrs", "risks", "checklist", "plan", "starter", "facts", "stack")})

    def log(self, actor: str, action: str, target: str, ai: bool = False, source: str = "", detail: str = "") -> None:
        self.audit.append({"n": len(self.audit) + 1, "at": time.strftime("%H:%M:%S"), "actor": actor,
                           "action": action, "target": target, "ai": ai, "source": source, "detail": detail})

    def checkpoint(self) -> None:
        self.undo_stack.append(self.snapshot())
        del self.undo_stack[:-20]

    def view(self) -> dict:
        return {"id": self.id, "client": self.client, "brief": self.brief, "adrs": list(self.adrs.values()),
                "risks": self.risks, "checklist": self.checklist, "plan": self.plan, "starter": self.starter,
                "facts": self.facts, "stack": self.stack, "audit": self.audit, "suggestions": self.suggestions,
                "can_undo": bool(self.undo_stack)}


class Session:
    def __init__(self):
        self.workspaces = {wid: Workspace(wid) for wid in WORKSPACES}


_sessions: OrderedDict[str, Session] = OrderedDict()


def session(sid: str) -> Session:
    sid = (sid or "anon")[:64]
    if sid not in _sessions:
        _sessions[sid] = Session()
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


def user(uid: str) -> dict:
    u = USERS.get(uid or "dana")
    if not u:
        raise Denied(401, "unknown user")
    return {"id": uid or "dana", **u}


def workspace(sid: str, uid: str, wid: str, write: bool = False) -> tuple[Workspace, dict]:
    u = user(uid)
    s = session(sid)
    if wid not in u["workspaces"] or wid not in s.workspaces:
        raise Denied(404, "no such workspace")
    if write and u["role"] != "consultant":
        raise Denied(403, f"{u['name']} has read-only access")
    return s.workspaces[wid], u


def set_status(ws: Workspace, u: dict, aid: str, status: str) -> None:
    if status not in ("accepted", "rejected", "proposed"):
        raise Denied(422, "status must be accepted, rejected or proposed")
    adr = ws.adrs.get(aid)
    if not adr:
        raise Denied(404, "no such decision")
    ws.checkpoint()
    old, adr["status"] = adr["status"], status
    ws.log(u["id"], f"adr_{status}", aid, ai=adr["source"] != "human", source=adr["source"],
           detail=f"{old} -> {status}")


def edit_decision(ws: Workspace, u: dict, aid: str, text: str) -> None:
    text = text.strip()
    if not text or len(text) > MAX_EDIT:
        raise Denied(422, f"decision text must be 1-{MAX_EDIT} characters")
    adr = ws.adrs.get(aid)
    if not adr:
        raise Denied(404, "no such decision")
    ws.checkpoint()
    before = adr["decision"]
    adr.update(decision=text, source="human", status="proposed")
    ws.log(u["id"], "adr_edit", aid, detail=f"was: {before[:120]}")


def toggle(ws: Workspace, u: dict, cid: str) -> None:
    item = next((c for c in ws.checklist if c["id"] == cid), None)
    if not item:
        raise Denied(404, "no such checklist item")
    ws.checkpoint()
    item["done"] = not item["done"]
    ws.log(u["id"], "checklist", cid, detail=f"done={item['done']}")


def set_brief(ws: Workspace, u: dict, text: str) -> None:
    text = text.strip()
    if not 20 <= len(text) <= MAX_BRIEF:
        raise Denied(422, f"brief must be 20-{MAX_BRIEF} characters")
    ws.checkpoint()
    ws.brief = text
    ws.suggestions = []
    ws.load(analyze(text))
    ws.log(u["id"], "regenerate", "workspace", ai=False, source="rules",
           detail="brief edited; decisions, risks, plan and checklist rebuilt")


def undo(ws: Workspace, u: dict) -> None:
    if not ws.undo_stack:
        raise Denied(409, "nothing to undo")
    snap = ws.undo_stack.pop()
    for k, v in snap.items():
        setattr(ws, k, v)
    ws.log(u["id"], "undo", "workspace", detail="restored the state before the last change")


def accept_suggestion(ws: Workspace, u: dict, sid: int) -> None:
    sug = next((s for s in ws.suggestions if s["id"] == sid and s["valid"]), None)
    if not sug:
        raise Denied(404, "no such valid suggestion")
    ws.checkpoint()
    ws.risks.append({"id": f"R-ai-{sid}", "title": sug["title"], "severity": "medium", "quote": sug["quote"],
                     "mitigation": "Review with the client; confirm or drop.", "source": sug["source"]})
    ws.suggestions = [s for s in ws.suggestions if s["id"] != sid]
    ws.log(u["id"], "risk_added", f"R-ai-{sid}", ai=True, source=sug["source"], detail=sug["title"])
