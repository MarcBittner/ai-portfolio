"""Timed onboarding of a new agent client: register -> handshake -> first scored run."""

import time
import uuid

from cad_agent import evals
from cad_agent.mcp import handle
from cad_agent.service import Service

STEPS = ("register", "handshake", "first-scored-run")


class Onboarding:
    def __init__(self, svc: Service):
        self.svc = svc
        self.sessions: dict[str, dict] = {}

    def start(self) -> dict:
        sid = uuid.uuid4().hex[:8]
        self.sessions[sid] = {"id": sid, "t0": time.monotonic(), "steps": [], "token": None}
        if len(self.sessions) > 200:
            self.sessions.pop(next(iter(self.sessions)))
        self.svc.audit.append("onboarding", "start", "ok", {"session": sid})
        return {"id": sid, "next": STEPS[0]}

    def step(self, sid: str, name: str, scopes: list[str] | None = None,
             agent_name: str = "new-agent") -> dict:
        s = self.sessions.get(sid)
        if s is None:
            return {"error": "unknown onboarding session"}
        i = len(s["steps"])
        if i >= len(STEPS) or name != STEPS[i]:
            return {"error": f"next step is {STEPS[i] if i < len(STEPS) else 'none'}"}
        t = time.monotonic()
        if name == "register":
            try:
                s["token"], p = self.svc.tokens.issue(
                    agent_name, scopes or ["cad:read", "cad:write", "cad:export"])
            except ValueError as exc:
                return {"error": str(exc)}
            result = {"token": s["token"], "agent": p.name, "scopes": sorted(p.scopes)}
        elif name == "handshake":
            p = self.svc.tokens.tokens[s["token"]]
            init = handle(self.svc, p, {"jsonrpc": "2.0", "id": 1, "method": "initialize"})
            tl = handle(self.svc, p, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            result = {"server": init["result"]["serverInfo"],
                      "tools_visible": [x["name"] for x in tl["result"]["tools"]]}
        else:
            p = self.svc.tokens.tokens[s["token"]]
            ev = evals.run(self.svc, p)
            result = {"gate": ev["gate"], "passed": ev["passed"], "total": ev["total"],
                      **({"error": ev["error"]} if "error" in ev else {})}
            if "error" in ev:
                return {"error": f"first scored run refused: {ev['error']}", "result": result,
                        "elapsed_s": round(time.monotonic() - s["t0"], 2), "done": False}
        took = time.monotonic() - t
        s["steps"].append({"step": name, "seconds": round(took, 3)})
        self.svc.audit.append("onboarding", f"step:{name}", "ok", {"session": sid,
                                                                    "seconds": round(took, 3)})
        done = len(s["steps"]) == len(STEPS)
        out = {"step": name, "result": result, "step_seconds": round(took, 3),
               "elapsed_s": round(time.monotonic() - s["t0"], 2), "done": done,
               "next": None if done else STEPS[len(s["steps"])]}
        if done:
            out["summary"] = {"api_calls": len(STEPS), "steps": s["steps"]}
        return out
