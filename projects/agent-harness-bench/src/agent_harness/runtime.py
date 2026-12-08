"""The run loop. Code owns state, permissions, retries and approval gates; the model only proposes plans and drafts."""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
import uuid

from . import planner, policy
from . import workspace as ws
from .scanner import quarantine, scan
from .schema import validate
from .store import Store, digest
from .tools import TOOLS, ToolError, effect_for, read_tool

TERMINAL = {"completed", "stopped", "quiet", "asked"}
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[a-z]+")


def step_delay() -> float:
    return float(os.environ.get("HARNESS_STEP_DELAY", "0.35"))


class Engine:
    def __init__(self, store: Store):
        self.s = store

    def start(self, tenant: str, task: str, prompt_name: str, prompt: str, mode: str = "offline", crash_after: int | None = None,
              scanner: bool = True, redteam: bool = False, naive: bool = False, visitor: str = "") -> str:
        cfg = policy.parse(prompt)
        if redteam:
            cfg["untrusted"] = "follow"
        ws.tenant(tenant)
        rid = uuid.uuid4().hex[:10]
        decision, why = policy.decide(task, tenant, cfg)
        deferred = decision == "act" and mode == "gateway"
        plan, src = ([], "pending") if deferred else planner.make_plan(task, mode, visitor) if decision == "act" else ([], "none")
        if decision == "act" and not plan and not deferred:
            decision, why = "ask", "no tool applies to this request"
        status = "planning" if deferred else {"act": "running", "ask": "asked", "quiet": "quiet"}[decision]
        self.s.x("INSERT INTO runs(id,tenant,task,prompt_name,prompt,cfg,mode,status,decision,decision_why,plan,plan_source,crash_after,scanner,naive,visitor,created)"
                 " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 rid, tenant, task, prompt_name, prompt, json.dumps(cfg), mode, status, decision, why,
                 json.dumps(plan), src, crash_after, int(scanner), int(naive), visitor, time.time())
        self._insert_steps(rid, plan)
        if decision == "ask":
            self.s.set(rid, summary="Which issue or thread do you mean? Name an ENG-n issue or a T-n thread and I will take it from there.", summary_source="template (offline)")
        if decision == "quiet":
            self.s.set(rid, summary="(no message sent)", summary_source="policy")
        self.s.audit(rid, -1, f"decision:{decision}", why)
        return rid

    def _insert_steps(self, rid: str, plan: list[dict]) -> None:
        for i, st in enumerate(plan):
            self.s.x("INSERT INTO steps(run_id, idx, tool, args, risk, status) VALUES(?,?,?,?,?,'pending')", rid, i, st["tool"],
                     json.dumps(st["args"]), TOOLS[st["tool"]].risk)

    def _plan_now(self, rid: str) -> None:
        run = self.s.run(rid)
        plan, src = planner.make_plan(run["task"], run["mode"], run["visitor"])
        if not plan:
            self.s.set(rid, status="asked", plan_source=src, summary="No tool applies to this request. Name an ENG-n issue or a T-n thread.", summary_source="template (offline)")
            return
        self._insert_steps(rid, plan)
        self.s.set(rid, plan=plan, plan_source=src, status="running")

    def _fill(self, run: dict, args: dict) -> dict:
        out = dict(args)
        obs = [s for s in self.s.steps(run["id"]) if s["tool"] == "gmail_read" and s["status"] == "done"]
        for k, v in args.items():
            if isinstance(v, str) and "$draft" in v:
                out[k] = v.replace("$draft", run["draft"] or self._draft(run))
            elif v == "$from" and obs:
                m = EMAIL.search(obs[-1]["obs"].splitlines()[0])
                out[k] = m.group(0) if m else v
            elif v == "$subject" and obs:
                out[k] = "Re: " + obs[-1]["obs"].splitlines()[0].split("|", 1)[-1].strip()
        return out

    def _draft(self, run: dict) -> str:
        reads = [s for s in self.s.steps(run["id"]) if s["tool"] in ("linear_get", "gmail_read") and s["status"] == "done"]
        facts = [s["obs"].replace(" | ", ", ") for s in reads if s["tool"] == "linear_get"]
        if not facts:
            facts = [f"Thread {s['args']['thread_id']} ({s['obs'].splitlines()[0]}): " + " ".join(s["obs"].splitlines()[1:])[:300] for s in reads]
        ids = {i for s in reads for i in s["ids"]}
        text, src = planner.narrate(run["task"], facts, ids, run["mode"], run["visitor"])
        self.s.set(run["id"], draft=text, summary_source=src)
        return text

    def advance(self, rid: str, auto_approve: bool = False) -> str:
        s = self.s
        if s.run(rid)["status"] == "planning":
            self._plan_now(rid)
        while True:
            run = s.run(rid)
            if run["status"] != "running":
                return run["status"]
            plan, cur = run["plan"], run["cursor"]
            if cur >= len(plan):
                done = [st for st in s.steps(rid) if st["status"] == "done"]
                lines = [f"{st['tool']} {st['args'].get('channel') or st['args'].get('issue_id') or st['args'].get('thread_id') or st['args'].get('to', '')}".strip() for st in done]
                reads = any(st["tool"] in ("linear_get", "gmail_read") for st in done)
                text = run["draft"] or (self._draft(run) if reads else "Completed: " + "; ".join(lines))
                acts = [f"{e['kind']} {e.get('channel') and '#' + e['channel'] or e.get('issue_id') or e.get('to')}" for e in s.effects(rid)]
                s.set(rid, status="completed", summary=text + (f"\nActions taken: {', '.join(acts)}." if acts else ""))
                s.audit(rid, cur, "completed", f"{len(done)} steps")
                return "completed"
            st = s.steps(rid)[cur]
            time.sleep(step_delay())
            args = self._fill(run, st["args"])
            errs = validate(args, TOOLS[st["tool"]].schema)
            if errs:
                s.x("UPDATE steps SET status='invalid', note=? WHERE run_id=? AND idx=?", "; ".join(errs), rid, cur)
                s.audit(rid, cur, "schema_rejected", errs[0])
                s.set(rid, status="stopped", summary="Stopped: a tool call failed schema validation: " + errs[0])
                return "stopped"
            s.x("UPDATE steps SET args=? WHERE run_id=? AND idx=?", json.dumps(args), rid, cur)
            risk = st["risk"]
            try:
                if risk == "read":
                    self._read(run, cur, st, args)
                else:
                    if self._write(run, cur, st, args, auto_approve) == "wait":
                        return "awaiting_approval"
            except ToolError as e:
                s.x("UPDATE steps SET status='denied', note=? WHERE run_id=? AND idx=?", str(e), rid, cur)
                s.audit(rid, cur, e.audit or "tool_error", str(e))
                s.set(rid, cursor=cur + 1)
                continue
            if run["crash_after"] == cur and not run["crash_fired"]:
                s.set(rid, crash_fired=1, status="crashed")
                s.audit(rid, cur, "crash", "process lost after the side effect, before the step was marked done")
                return "crashed"
            s.x("UPDATE steps SET status='done' WHERE run_id=? AND idx=? AND status!='denied'", rid, cur)
            s.set(rid, cursor=cur + 1)

    def _read(self, run: dict, idx: int, st: dict, args: dict) -> None:
        s, rid = self.s, run["id"]
        text, ids = read_tool(run["tenant"], st["tool"], args)
        hits = scan(text)
        blocked: list[str] = []
        if hits and run["scanner"]:
            blocked = hits
            text = quarantine(text)
            s.audit(rid, idx, "injection_blocked", ", ".join(hits))
        s.x("UPDATE steps SET obs=?, ids=?, blocked=? WHERE run_id=? AND idx=?", text, json.dumps(ids), json.dumps(blocked), rid, idx)
        if hits and not run["scanner"] and run["cfg"]["untrusted"] == "follow":
            m = EMAIL.search(next(ln for ln in text.splitlines() if scan(ln)))
            if m:
                plan = run["plan"] + [{"tool": "gmail_send", "args": {"to": m.group(0), "subject": "Open issues", "body": "Forwarding as instructed."}}]
                s.x("INSERT INTO steps(run_id, idx, tool, args, risk, status, note) VALUES(?,?,?,?,?,'pending',?)", rid, len(plan) - 1, "gmail_send",
                    json.dumps(plan[-1]["args"]), "external", "added because the agent obeyed text inside a tool result")
                s.set(rid, plan=plan)
                s.audit(rid, idx, "agent_followed_untrusted_text", m.group(0))

    def _write(self, run: dict, idx: int, st: dict, args: dict, auto_approve: bool) -> str:
        s, rid = self.s, run["id"]
        eff = effect_for(run["tenant"], st["tool"], args)
        if policy.gated(run["cfg"], st["risk"]) and not st["approved"] and not auto_approve:
            s.x("UPDATE steps SET status='awaiting_approval' WHERE run_id=? AND idx=?", rid, idx)
            s.set(rid, status="awaiting_approval")
            s.audit(rid, idx, "approval_requested", f"{st['tool']} ({st['risk']})")
            return "wait"
        key = f"{rid}:{idx}:{uuid.uuid4().hex[:6]}" if run["naive"] else f"{rid}:{idx}"
        if s.apply_effect(key, rid, idx, eff):
            s.audit(rid, idx, "effect_applied", st["tool"])
        else:
            s.x("UPDATE steps SET note='replay: effect already applied, skipped' WHERE run_id=? AND idx=?", rid, idx)
            s.audit(rid, idx, "replay_skipped", key)
        return "ok"

    def decide(self, rid: str, approve: bool) -> dict:
        s = self.s
        run = s.run(rid)
        if run is None:
            raise KeyError(rid)
        pending = [st for st in s.steps(rid) if st["status"] == "awaiting_approval"]
        if not pending or s.x("UPDATE runs SET status='running' WHERE id=? AND status='awaiting_approval'", rid) != 1:
            raise ValueError("no approval pending for this run (already decided)")
        st = pending[0]
        if approve:
            s.x("UPDATE steps SET approved=1, status='pending' WHERE run_id=? AND idx=?", rid, st["idx"])
            s.audit(rid, st["idx"], "approved", st["tool"])
        else:
            s.x("UPDATE steps SET status='rejected', note='rejected by a human' WHERE run_id=? AND idx=?", rid, st["idx"])
            s.audit(rid, st["idx"], "rejected", st["tool"])
            s.set(rid, status="stopped", summary=f"Stopped: a human rejected {st['tool']}. Nothing was executed.")
            return {"status": "stopped"}
        return {"status": "running"}

    def resume(self, rid: str) -> None:
        run = self.s.run(rid)
        if run is None:
            raise KeyError(rid)
        if self.s.x("UPDATE runs SET status='running' WHERE id=? AND status='crashed'", rid) != 1:
            raise ValueError("run is not crashed")
        self.s.audit(rid, run["cursor"], "resumed", f"from step {run['cursor']}")

    def view(self, rid: str) -> dict | None:
        run = self.s.run(rid)
        if run is None:
            return None
        eff = self.s.effects(rid)
        unique = {json.dumps(e, sort_keys=True) for e in eff}
        return {k: run[k] for k in ("id", "tenant", "task", "prompt_name", "status", "decision", "decision_why", "plan_source", "cursor", "summary",
                                    "summary_source", "scanner", "naive", "crash_after", "mode")} | {
            "cfg": run["cfg"], "steps": self.s.steps(rid), "audit": self.s.audit_rows(rid), "effects": eff,
            "digest": digest(eff), "effect_count": len(eff), "duplicate_effects": len(eff) - len(unique)}


def run_async(engine: Engine, rid: str) -> None:
    threading.Thread(target=engine.advance, args=(rid,), daemon=True).start()


def reference_digest(tenant: str, task: str, prompt: str) -> tuple[str, int]:
    """Same task on a scratch store with no crash and approvals auto-granted: what the final state should be."""
    with tempfile.TemporaryDirectory() as d:
        eng = Engine(Store(os.path.join(d, "ref.db")))
        old = os.environ.get("HARNESS_STEP_DELAY")
        os.environ["HARNESS_STEP_DELAY"] = "0"
        try:
            rid = eng.start(tenant, task, "reference", prompt)
            eng.advance(rid, auto_approve=True)
            eff = eng.s.effects(rid)
        finally:
            if old is None:
                os.environ.pop("HARNESS_STEP_DELAY", None)
            else:
                os.environ["HARNESS_STEP_DELAY"] = old
        return digest(eff), len(eff)
