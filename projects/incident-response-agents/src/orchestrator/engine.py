"""Incident engine: parallel alerts through five stages, a gate on risky calls, a journal that
makes a crashed run resumable without repeating side effects."""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from orchestrator import guard, llm
from orchestrator.store import Store, dumps
from orchestrator.tasks import AREAS, BY_ID, STAGES, TASKS
from orchestrator.tools import TOOLS, SchemaError, execute, validate_args

LLM_TASKS_PER_RUN = 3
WORKERS = 4
MAX_RUNS = 12
PRICE_PER_MTOK = 3.0  # reference list price used for the estimate column; gateway calls are free


class SimulatedCrash(Exception):
    pass


class AlreadyDecided(Exception):
    pass


class NotFound(Exception):
    pass


class Run:
    def __init__(self, policy: str, use_llm: bool, crash_after: int | None, visitor: str,
                 tasks: list[str]) -> None:
        self.id = uuid.uuid4().hex[:8]
        self.policy = policy
        self.use_llm = use_llm
        self.crash_after = crash_after
        self.visitor = visitor
        self.tasks = tasks
        self.crashed = False
        self.active = 0
        self.effects_this_process = 0
        self.llm_used = 0
        self.lock = threading.Lock()
        self.created = time.time()


class Engine:
    def __init__(self) -> None:
        self.store = Store()
        self.runs: OrderedDict[str, Run] = OrderedDict()
        self.lock = threading.Lock()

    def start(self, policy: str = "strict", use_llm: bool = False, crash_after: int | None = None,
              visitor: str = "", tasks: list[str] | None = None, wait: bool = False) -> Run:
        if policy not in ("strict", "lax"):
            raise ValueError("policy must be strict or lax")
        ids = tasks or [t["id"] for t in TASKS]
        if any(i not in BY_ID for i in ids):
            raise ValueError("unknown task")
        run = Run(policy, use_llm and llm.configured(), crash_after, visitor, ids)
        with self.lock:
            self.runs[run.id] = run
            while len(self.runs) > MAX_RUNS:
                old, _ = self.runs.popitem(last=False)
                self.store.drop(old)
        self.store.event(run.id, "run started")
        self._launch(run, wait)
        return run

    def get(self, run_id: str) -> Run:
        run = self.runs.get(run_id)
        if run is None:
            raise NotFound(run_id)
        return run

    def resume(self, run_id: str, wait: bool = False) -> Run:
        run = self.get(run_id)
        with run.lock:
            if not run.crashed:
                raise AlreadyDecided("run is not crashed")
            run.crashed = False
            run.crash_after = None
        self.store.event(run.id, "resume requested: re-reading the journal")
        self._launch(run, wait)
        return run

    def _launch(self, run: Run, wait: bool) -> None:
        def go() -> None:
            with ThreadPoolExecutor(WORKERS) as pool:
                list(pool.map(lambda t: self._task(run, t), run.tasks))
            with run.lock:
                run.active -= 1
            self.store.event(run.id, "crashed" if run.crashed else "pass complete")

        with run.lock:
            run.active += 1
        if wait:
            go()
        else:
            threading.Thread(target=go, daemon=True).start()

    def _task(self, run: Run, task_id: str) -> None:
        try:
            for stage in STAGES:
                if run.crashed:
                    return
                row = self.store.q("SELECT status FROM stages WHERE run=? AND task=? AND stage=?",
                                   run.id, task_id, stage)
                if row and row[0]["status"] == "done":
                    continue
                if row and row[0]["status"] in ("failed", "blocked"):
                    return
                if self._stage(run, task_id, stage) != "done":
                    return
        except SimulatedCrash:
            with run.lock:
                run.crashed = True
            self.store.event(run.id, f"{task_id}: process crashed between a side effect and its journal write")

    def _set(self, run: Run, task: str, stage: str, status: str, detail: str = "",
             tokens: int = 0, ms: int = 0, tier: str = "") -> None:
        cost = round(tokens * PRICE_PER_MTOK / 1_000_000, 6)
        self.store.x("INSERT OR REPLACE INTO stages(run,task,stage,status,detail,tokens,cost,ms,tier) "
                     "VALUES(?,?,?,?,?,?,?,?,?)", run.id, task, stage, status, detail, tokens, cost, ms, tier)
        self.store.event(run.id, f"{task}/{stage}: {status}")

    def _stage(self, run: Run, task_id: str, stage: str) -> str:
        task = BY_ID[task_id]
        t0 = time.monotonic()
        if stage == "triage":
            detail, tokens, tier = self._triage(run, task)
            self._set(run, task_id, stage, "done", detail, tokens, _ms(t0), tier)
            return "done"
        if stage == "plan":
            detail = self._plan(task)
            self._set(run, task_id, stage, "done", detail, len(detail) // 4 + 20, _ms(t0))
            return "done"
        calls = task["plan"][stage]
        tokens = 40 + len(task["ticket"]) // 4
        for seq, (tool, args) in enumerate(calls):
            status, note, text = self._call(run, task_id, stage, seq, tool, args)
            tokens += len(text) // 4
            if status == "awaiting":
                self._set(run, task_id, stage, "awaiting_approval", note, tokens, _ms(t0))
                return "awaiting_approval"
            if status in ("blocked", "denied", "failed"):
                self._set(run, task_id, stage, "failed" if status == "failed" else "blocked",
                          note, tokens, _ms(t0))
                return status
        self._set(run, task_id, stage, "done", f"{len(calls)} call(s)", tokens, _ms(t0))
        return "done"

    def _plan(self, task: dict) -> str:
        acts = ", ".join(f"{tool}({args.get('service', args.get('queue', ''))})"
                         for tool, args in task["plan"]["act"])
        return f"act with {acts}; accept when the alert clears"

    def _triage(self, run: Run, task: dict) -> tuple[str, int, str]:
        rule = f"area={task['area']} risk={task['risk']} (rules)"
        if not run.use_llm:
            return rule, 30, "rules"
        with run.lock:
            take = run.llm_used < LLM_TASKS_PER_RUN
            if take:
                run.llm_used += 1
        if not take:
            return rule + " (model budget for this run used)", 30, "rules"
        system = ("Which category does this alert belong to? Answer with exactly one word from: "
                  "latency, capacity, deploy, security, queue, other.")
        try:
            ans = llm.chat(system, f"{task['title']}. {task['ticket']}", run.visitor, max_tokens=6)
        except llm.LLMUnavailable as exc:
            return f"{rule} (model unavailable: {exc})", 30, "rules"
        area = parse_area(ans.text)
        tier = f"{ans.tier}: {ans.label}"
        tokens = ans.tokens_in + ans.tokens_out
        if area is None:
            return f"{rule} (model output rejected)", tokens, tier
        if area != task["area"]:
            return (f"area={task['area']} risk={task['risk']} (model said {area}; the rules disagree and win)",
                    tokens, tier)
        return f"area={area} risk={task['risk']} (model agrees with the rules)", tokens, tier

    def _call(self, run: Run, task_id: str, stage: str, seq: int, tool: str, args: dict
              ) -> tuple[str, str, str]:
        rows = self.store.q("SELECT * FROM calls WHERE run=? AND task=? AND stage=? AND seq=?",
                            run.id, task_id, stage, seq)
        if rows:
            row = rows[0]
            if row["status"] in ("done", "blocked", "failed", "denied"):
                return row["status"], row["note"], row["result"]
            if row["status"] == "awaiting":
                return "awaiting", row["note"], ""
        else:
            self.store.x("INSERT INTO calls(run,task,stage,seq,tool,args,status) VALUES(?,?,?,?,?,?,'running')",
                         run.id, task_id, stage, seq, tool, dumps(args))
        return self._run_call(run, task_id, stage, seq, tool, args, approved=False)

    def _finish(self, run: Run, task_id: str, stage: str, seq: int, status: str, result: str,
                note: str) -> tuple[str, str, str]:
        self.store.x("UPDATE calls SET status=?, result=?, note=? WHERE run=? AND task=? AND stage=? AND seq=?",
                     status, result, note, run.id, task_id, stage, seq)
        return status, note, result

    def _run_call(self, run: Run, task_id: str, stage: str, seq: int, tool: str, args: dict,
                  approved: bool) -> tuple[str, str, str]:
        try:
            validate_args(tool, args)
        except SchemaError as exc:
            return self._finish(run, task_id, stage, seq, "blocked", "", f"schema rejected: {exc}")
        spec = TOOLS[tool]
        if spec.risky and run.policy == "strict" and not approved:
            self.store.x("UPDATE calls SET status='awaiting', note=? WHERE run=? AND task=? AND stage=? AND seq=?",
                         f"{tool} held for human approval", run.id, task_id, stage, seq)
            return "awaiting", f"{tool} held for human approval", ""
        patched = {json.loads(r["args"])["service"]
                   for r in self.store.q("SELECT args FROM calls WHERE run=? AND task=? "
                                         "AND tool IN ('apply_fix','rollback_deploy') AND status='done'",
                                         run.id, task_id)}
        note = ""
        if spec.side_effect:
            key = f"{task_id}:{tool}:{hashlib.sha1(dumps(args).encode()).hexdigest()[:8]}"
            fresh = self.store.x("INSERT OR IGNORE INTO effects VALUES(?,?,?,?)", run.id, key, tool, dumps(args))
            if fresh:
                with run.lock:
                    run.effects_this_process += 1
                    crash = run.crash_after is not None and run.effects_this_process >= run.crash_after
                if crash:
                    raise SimulatedCrash()
            else:
                note = "side effect already applied before the crash; not repeated"
        result = execute(tool, args, patched)
        if run.policy == "strict":
            reason = guard.scan(result)
            if reason:
                return self._finish(run, task_id, stage, seq, "blocked", "", f"injection blocked: {reason}")
        if tool == "check_health" and "failed" in result:
            return self._finish(run, task_id, stage, seq, "failed", result, result)
        return self._finish(run, task_id, stage, seq, "done", result, note)

    def decide(self, run_id: str, call_id: int, approve: bool) -> None:
        run = self.get(run_id)
        rows = self.store.q("SELECT * FROM calls WHERE id=? AND run=?", call_id, run_id)
        if not rows:
            raise NotFound(str(call_id))
        row = rows[0]
        claimed = self.store.x("UPDATE calls SET status='deciding' WHERE id=? AND status='awaiting'", call_id)
        if not claimed:
            raise AlreadyDecided("this call was already decided")
        task, stage, seq = row["task"], row["stage"], row["seq"]
        args = json.loads(row["args"])
        if not approve:
            self._finish(run, task, stage, seq, "denied", "", f"{row['tool']} denied by a human")
            self._set(run, task, stage, "blocked", f"{row['tool']} denied by a human")
            return
        self.store.event(run_id, f"{task}: {row['tool']} approved")
        status, note, _ = self._run_call(run, task, stage, seq, row["tool"], args, approved=True)
        if status == "done":
            self._task(run, task)
        else:
            self._set(run, task, stage, "failed" if status == "failed" else "blocked", note)

    def snapshot(self, run_id: str) -> dict:
        run = self.get(run_id)
        stages = self.store.q("SELECT * FROM stages WHERE run=?", run_id)
        by = {(s["task"], s["stage"]): s for s in stages}
        calls = self.store.q("SELECT * FROM calls WHERE run=? ORDER BY id", run_id)
        tasks = []
        for tid in run.tasks:
            t = BY_ID[tid]
            row_stages = {}
            for st in STAGES:
                s = by.get((tid, st))
                row_stages[st] = None if s is None else {
                    "status": s["status"], "detail": s["detail"], "tokens": s["tokens"],
                    "cost": s["cost"], "ms": s["ms"], "tier": s["tier"]}
            tasks.append({"id": tid, "title": t["title"], "stages": row_stages,
                          "status": _task_status(row_stages)})
        statuses = [t["status"] for t in tasks]
        if run.crashed:
            status = "crashed"
        elif run.active:
            status = "running"
        elif "awaiting_approval" in statuses:
            status = "awaiting_approval"
        else:
            status = "done"
        return {
            "id": run.id, "policy": run.policy, "status": status, "use_llm": run.use_llm,
            "tasks": tasks,
            "calls": [{"id": c["id"], "task": c["task"], "stage": c["stage"], "tool": c["tool"],
                       "args": json.loads(c["args"]), "status": c["status"],
                       "result": c["result"][:160], "note": c["note"]} for c in calls],
            "effects": [dict(r) for r in self.store.q(
                "SELECT key, tool FROM effects WHERE run=? ORDER BY rowid", run_id)],
            "totals": {"tokens": sum(s["tokens"] for s in stages),
                       "cost": round(sum(s["cost"] for s in stages), 6),
                       "done": statuses.count("done"), "failed": statuses.count("failed"),
                       "blocked": statuses.count("blocked"),
                       "awaiting": statuses.count("awaiting_approval")},
            "version": self.store.version(run_id),
        }

    def final_state(self, run_id: str) -> dict:
        snap = self.snapshot(run_id)
        return {"tasks": {t["id"]: {s: (v or {}).get("status") for s, v in t["stages"].items()}
                          for t in snap["tasks"]},
                "effects": sorted(e["key"] for e in snap["effects"])}

    def trace(self, run_id: str, task_id: str | None = None) -> list[dict]:
        snap = self.snapshot(run_id)
        return [c for c in snap["calls"] if task_id in (None, c["task"])]


def _task_status(stages: dict) -> str:
    for st in reversed(STAGES):
        s = stages[st]
        if s and s["status"] != "done":
            return s["status"]
    return "done" if stages["verify"] else "running"


def _ms(t0: float) -> int:
    return int((time.monotonic() - t0) * 1000)


def parse_area(text: str) -> str | None:
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in AREAS:
            return word
    return None
