"""Core service: scoped tool execution, a bounded job queue and the audit trail."""

import hashlib
import itertools
import queue
import threading
import time

from cad_agent import cad, sandbox, tools
from cad_agent.audit import AuditLog
from cad_agent.auth import Principal, TokenStore, allowed

WORKERS = 2
MAX_JOBS = 60
MAX_WAITING = 8  # over all tokens, because anyone can get a new one


class Service:
    def __init__(self, audit: AuditLog | None = None):
        self.audit = audit or AuditLog()
        self.tokens = TokenStore()
        self.ws = tools.Workspace()
        self.jobs: dict[str, dict] = {}
        self.q: queue.Queue = queue.Queue()
        self.ids = itertools.count(1)
        self.lock = threading.Lock()
        for _ in range(WORKERS):
            threading.Thread(target=self._worker, daemon=True).start()

    def submit(self, principal: Principal, tool: str, args: dict, now: bool = False) -> dict:
        """``now``: the caller waits for the result, so refuse instead of queueing behind others."""
        denial = self._precheck(principal, tool, args)
        if denial:
            rec = self.audit.append(principal.name, f"submit:{tool}", "denied", denial)
            return {"status": "rejected", "error": denial["reason"], "audit_seq": rec["seq"]}
        with self.lock:
            pending = sum(1 for j in self.jobs.values()
                          if j["actor"] == principal.name and j["status"] in ("queued", "running"))
            if pending >= principal.max_queued:
                reason = f"queue quota: {pending} jobs pending (max {principal.max_queued})"
                rec = self.audit.append(principal.name, f"submit:{tool}", "denied",
                                        {"reason": reason, "control": "queue-quota"})
                return {"status": "rejected", "error": reason, "audit_seq": rec["seq"]}
            waiting = sum(1 for j in self.jobs.values() if j["status"] in ("queued", "running"))
            if waiting >= (WORKERS if now else MAX_WAITING) or (now and not sandbox.has_free_slot()):
                rec = self.audit.append(principal.name, f"submit:{tool}", "denied",
                                        {"reason": sandbox.BUSY, "control": "busy"})
                return {"status": "rejected", "error": sandbox.BUSY, "control": "busy",
                        "audit_seq": rec["seq"]}
            jid = f"j{next(self.ids)}"
            job = {"id": jid, "actor": principal.name, "tool": tool, "args": args,
                   "status": "queued", "submitted": time.time()}
            self.jobs[jid] = job
            if len(self.jobs) > MAX_JOBS:
                self.jobs.pop(next(iter(self.jobs)))
        job["audit_seq"] = self.audit.append(
            principal.name, f"submit:{tool}", "queued",
            {"job": jid, "args": _summ(tool, args)})["seq"]
        self.q.put((jid, principal))
        return self.view(job)

    def _precheck(self, principal: Principal, tool: str, args: dict) -> dict | None:
        if tool not in tools.TOOLS:
            return {"reason": f"unknown tool {tool!r}", "control": "tool-registry"}
        if not allowed(principal, tool):
            return {"reason": f"{principal.name} lacks the scope for {tool}",
                    "control": "scope-check", "need": tools.scope_for(tool)}
        err = tools.validate(tool, args)
        if err:
            return {"reason": err, "control": "schema-validation"}
        return None

    def _worker(self) -> None:
        while True:
            jid, principal = self.q.get()
            job = self.jobs.get(jid)
            if job is None:
                continue
            job.update(status="running", started=time.time())
            try:
                job["result"] = self._execute(principal, job)
                job["status"] = job["result"].pop("_status", "done")
            except tools.ToolError as exc:
                job.update(status="failed", error=str(exc), control=exc.kind)
            except Exception as exc:  # noqa: BLE001
                job.update(status="failed", error=f"{type(exc).__name__}: {exc}"[:200])
            job["finished"] = time.time()
            detail = {"job": jid, "args": _summ(job["tool"], job["args"]),
                      "duration_ms": int((job["finished"] - job["started"]) * 1000)}
            res = job.get("result") or {}
            if job["tool"] == "run_cad_script":
                detail.update(script_sha256=res.get("script_sha256"), limits=res.get("limits"),
                              denied=res.get("denied"), files_read=res.get("files_read"),
                              sandbox_status=res.get("status"))
            if job.get("error"):
                detail["error"] = job["error"]
            rec = self.audit.append(principal.name, f"run:{job['tool']}", job["status"], detail)
            job["run_audit_seq"], job["run_hash"] = rec["seq"], rec["hash"]

    def _execute(self, principal: Principal, job: dict) -> dict:
        if job["tool"] != "run_cad_script":
            return tools.call(self.ws, principal, job["tool"], job["args"])
        code = job["args"]["code"]
        res = sandbox.run_script(code)
        res["script_sha256"] = _sha256(code)
        res["script_head"] = code[:160].encode(errors="replace").decode()
        if res.get("part") and res["status"] == "ok":
            part = cad.from_dict(res["part"])
            res["part_id"] = self.ws.put(part, principal.name)
        status = res["status"]
        res["_status"] = ("done" if status == "ok" else
                          "killed" if status.startswith("killed") else
                          "denied" if status in ("denied", "LEAK") else "failed")
        return res

    def view(self, job: dict) -> dict:
        out = {k: v for k, v in job.items() if k != "args"}
        out["args"] = _summ(job["tool"], job["args"])
        return out

    def wait(self, jid: str, timeout: float = 20) -> dict:
        end = time.time() + timeout
        job = self.jobs[jid]
        while job["status"] in ("queued", "running") and time.time() < end:
            time.sleep(0.03)
        return self.view(job)

    def call_sync(self, principal: Principal, tool: str, args: dict) -> dict:
        """MCP path: run now (light tools) or via the queue (scripts); always audited."""
        if tool == "run_cad_script":
            sub = self.submit(principal, tool, args, now=True)
            if sub["status"] == "rejected":
                raise tools.ToolError(sub.get("control", "denied"), sub["error"])
            done = self.wait(sub["id"])
            if done["status"] in ("failed",) and "result" not in done:
                raise tools.ToolError(done.get("control", "error"), done.get("error", "failed"))
            return {"job": done["id"], "status": done["status"], **_strip(done.get("result", {}))}
        try:
            result = tools.call(self.ws, principal, tool, args)
        except tools.ToolError as exc:
            self.audit.append(principal.name, f"tool:{tool}", "denied" if exc.kind in (
                "permission", "bad-arguments", "unknown-tool") else "error",
                {"args": _summ(tool, args), "reason": str(exc), "control": exc.kind})
            raise
        self.audit.append(principal.name, f"tool:{tool}", "ok",
                          {"args": _summ(tool, args), "part_id": result.get("part_id")})
        return result


def _strip(res: dict) -> dict:
    return {k: v for k, v in res.items() if k not in ("part",)}


def _sha256(code: str) -> str:
    return hashlib.sha256(code.encode(errors="surrogatepass")).hexdigest()


def _summ(tool: str, args: dict) -> dict:
    if tool == "run_cad_script":
        code = str(args.get("code", ""))
        return {"code_sha256": _sha256(code)[:16], "bytes": len(code)}
    return {k: v for k, v in args.items() if k != "svg"}
