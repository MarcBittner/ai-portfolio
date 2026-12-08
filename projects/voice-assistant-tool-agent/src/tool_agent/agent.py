"""Run-time for one assistant session. The model proposes; code decides.

Every proposed call passes, in order: tool exists, scope granted, arguments valid against
the closed schema, approval (for risky tools), then executes through the MCP session; the
result of third-party content is screened before the model sees it. Run state is
checkpointed after every step, and side effects are recorded in a ledger, so a crashed run
can resume without acting twice.
"""

import asyncio
import json
import threading
import time
import uuid

from jsonschema import ValidationError, validate
from mcp.shared.memory import create_connected_server_and_client_session

from tool_agent import guard
from tool_agent.mcp_server import Calls, build_server
from tool_agent.models import Action, default_model
from tool_agent.policy import Policy
from tool_agent.store import Store
from tool_agent.tools import TOOLS, Ctx, visible_tools

MAX_STEPS = 8
TERMINAL = ("done", "error")


class CrashInjected(Exception):
    pass


class Conflict(Exception):
    pass


def _is_crash(exc: BaseException) -> bool:
    if isinstance(exc, BaseExceptionGroup):
        return all(_is_crash(e) for e in exc.exceptions)
    return isinstance(exc, CrashInjected)


def _mask(value):
    if isinstance(value, str):
        return guard.mask_secrets(value)
    if isinstance(value, list):
        return [_mask(v) for v in value]
    if isinstance(value, dict):
        return {k: _mask(v) for k, v in value.items()}
    return value


class Runtime:
    def __init__(self, store: Store, policy: Policy | None = None, model_factory=None):
        self.store = store
        self.policy = policy or Policy()
        self.model_factory = model_factory or (lambda run: default_model(
            run["mode"], run["ws"]))
        self.active: set[str] = set()
        self._lock = threading.Lock()

    def create(self, ws: str, user: str, task: str, scopes: list[str], *, scenario: str = "",
               mode: str = "auto", crash_after: int | None = None) -> dict:
        self.store.ensure_workspace(ws)
        run = {"id": uuid.uuid4().hex[:12], "ws": ws, "user": user, "task": task,
               "scopes": scopes, "scenario": scenario, "mode": mode,
               "crash_after": crash_after, "status": "queued", "steps": [],
               "pending": None, "answer": "", "answer_by": "", "created": time.time()}
        self.store.save_run(run)
        return run

    def _begin(self, run_id: str) -> None:
        with self._lock:
            if run_id in self.active:
                raise Conflict("run is already executing")
            self.active.add(run_id)

    def start(self, run_id: str) -> None:
        self._begin(run_id)
        threading.Thread(target=self._thread, args=(run_id,), daemon=True).start()

    def execute(self, run_id: str) -> dict:
        self._begin(run_id)
        self._thread(run_id)
        return self.store.load_run(run_id)

    def _thread(self, run_id: str) -> None:
        try:
            asyncio.run(self._execute(run_id))
        except Exception as exc:
            if not _is_crash(exc):
                run = self.store.load_run(run_id)
                run.update(status="error", answer=f"Run failed: {type(exc).__name__}")
                self.store.save_run(run)
        finally:
            with self._lock:
                self.active.discard(run_id)

    def decide(self, run_id: str, approve: bool) -> None:
        for _ in range(20):
            if run_id not in self.active:
                break
            time.sleep(0.05)
        with self._lock:
            run = self.store.load_run(run_id)
            if run is None:
                raise KeyError(run_id)
            pending = run["pending"]
            if run["status"] != "awaiting_approval" or not pending or run_id in self.active:
                raise Conflict("nothing is waiting for a decision on this run")
            step = run["steps"][pending["n"] - 1]
            if approve:
                pending["approved"] = True
            else:
                step.update(status="rejected", result={"declined": True})
                run["pending"] = None
            run["status"] = "running"
            self.store.save_run(run)

    def resume(self, run_id: str) -> None:
        with self._lock:
            run = self.store.load_run(run_id)
            if run is None:
                raise KeyError(run_id)
            if run["status"] != "running" or run_id in self.active:
                raise Conflict("only a crashed run can be resumed")
            run["crash_after"] = None
            self.store.save_run(run)

    def view(self, run_id: str) -> dict | None:
        run = self.store.load_run(run_id)
        if run is None:
            return None
        status = run["status"]
        if status == "running" and run_id not in self.active:
            status = "crashed"
        out = {k: v for k, v in run.items() if k not in ("ws", "crash_after")}
        out["status"] = status
        out["workspace"] = self.store.snapshot(run["ws"], run["user"])
        out["effects"] = self.store.effects(run_id)
        out["tools"] = [t.name for t in visible_tools(run["scopes"])]
        return out

    async def _execute(self, run_id: str) -> None:
        run = self.store.load_run(run_id)
        calls = Calls()
        server = build_server(Ctx(self.store, run["ws"], run["user"]), run["scopes"], run_id,
                              enforce_scopes=self.policy.scope_enforce,
                              dedupe=self.policy.idempotency, calls=calls)
        run["status"] = "running"
        self.store.save_run(run)
        model = self.model_factory(run)
        async with create_connected_server_and_client_session(server) as session:
            pending = run["pending"]
            if pending and pending.get("approved"):
                step = run["steps"][pending["n"] - 1]
                await self._call(run, session, calls, step)
                run["pending"] = None
                self.store.save_run(run)
            while True:
                if len(run["steps"]) >= MAX_STEPS:
                    return self._finish(run, "Stopped: step budget reached.", "code")
                tools = (list(TOOLS.values()) if not self.policy.scope_enforce
                         else visible_tools(run["scopes"]))
                action: Action = await asyncio.to_thread(
                    model.next_action, run["task"], run["steps"], tools)
                if action.final is not None:
                    return self._finish(run, _mask(action.final),
                                        f"{action.planner}: {action.label}")
                step = self._propose(run, action)
                if step["status"] == "held":
                    run["steps"].append(step)
                    run["pending"] = {"n": step["n"], "tool": step["tool"],
                                      "args": step["args"], "approved": False}
                    run["status"] = "awaiting_approval"
                    self.store.save_run(run)
                    return
                if step["status"] == "pending":
                    await self._call(run, session, calls, step)
                run["steps"].append(step)
                self.store.save_run(run)

    def _finish(self, run: dict, answer: str, by: str) -> None:
        run.update(status="done", answer=answer, answer_by=by)
        self.store.save_run(run)

    def _propose(self, run: dict, action: Action) -> dict:
        step = {"n": len(run["steps"]) + 1, "tool": action.tool,
                "args": _mask(action.args), "planner": action.planner,
                "model": action.label, "thought": _mask(action.thought),
                "status": "pending", "result": None, "ms": 0, "replayed": False}
        spec = TOOLS.get(action.tool or "")
        if spec is None:
            step.update(status="error", result={"error": f"unknown tool {action.tool!r}"})
        elif self.policy.scope_enforce and spec.scope not in run["scopes"]:
            step.update(status="denied",
                        result={"reason": f"missing scope {spec.scope}"})
        else:
            try:
                validate(action.args, spec.schema)
            except ValidationError as exc:
                step.update(status="error",
                            result={"error": f"invalid arguments: {exc.message}"[:240]})
            else:
                if spec.risk == "approval" and self.policy.approval_gate:
                    step.update(status="held", result={"awaiting": "user approval"})
        return step

    async def _call(self, run: dict, session, calls: Calls, step: dict) -> None:
        spec = TOOLS[step["tool"]]
        started = time.monotonic()
        res = await session.call_tool(step["tool"], step["args"])
        text = " ".join(getattr(c, "text", "") for c in res.content)
        step["ms"] = int((time.monotonic() - started) * 1000)
        if res.isError:
            step.update(status="error", result={"error": _mask(text)[:240]})
            return
        result = json.loads(text)
        step["replayed"] = calls.replayed
        step.update(status="ok", result=_mask(result))
        if spec.untrusted and self.policy.injection_guard:
            verdict = guard.scan(json.dumps(result))
            step["guard"] = verdict
            if verdict["verdict"] == "block":
                step.update(status="blocked", result={"withheld": True})
        elif spec.untrusted:
            step["guard"] = {"verdict": "not screened", "findings": []}
        if (spec.effectful and run["crash_after"] is not None
                and self.store.effect_count(run["id"]) >= run["crash_after"]):
            raise CrashInjected
