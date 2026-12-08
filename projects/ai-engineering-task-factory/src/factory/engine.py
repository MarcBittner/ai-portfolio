"""Factory engine: tickets fan out to agents in isolated worktrees, each attempt returns a diff with
test, lint and review evidence, and a supervisor retries or escalates. A journal makes a crashed run
resumable without repeating a side effect."""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from factory import guard, llm, worktree
from factory.store import Store, dumps
from factory.tasks import AREAS, BY_ID, LLM_REVIEW, LLM_TRIAGE, MAX_ATTEMPTS, TASKS
from factory.tools import TOOLS, SchemaError, execute, injected_call, validate_args

WORKERS = 4
MAX_RUNS = 12
PRICE_PER_MTOK = 3.0  # reference list price for the estimate column; gateway calls are free
TERMINAL_CALL = ("done", "blocked", "failed", "denied")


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
        self.policy, self.use_llm, self.crash_after = policy, use_llm, crash_after
        self.visitor, self.tasks = visitor, tasks
        self.crashed = False
        self.active = 0
        self.effects_this_process = 0
        self.lock = threading.Lock()
        self.created = time.time()
        self.finished: float | None = None


def _split(stage: str) -> tuple[str, int]:
    base, _, n = stage.partition("#")
    return base, int(n or 0)


def _plan(task: dict, base: str, n: int) -> list[tuple[str, dict]]:
    if base == "implement":
        return ([("read_file", {"path": p}) for p in task["read"]]
                + [("write_patch", {"path": p, "content": c}) for p, c in task["attempts"][n - 1]])
    if base == "verify":
        paths = [p for p, _ in task["attempts"][n - 1] if p.endswith(".py") and p.startswith("src/")]
        return [("run_tests", {"path": task["tests"]})] + [("run_lint", {"path": p}) for p in paths]
    if base == "review":
        return [("review_diff", {"scope": ",".join(task["scope"])})]
    if base == "merge":
        branch, title = task["pr"]
        calls = [("open_pr", {"branch": branch, "title": title}), ("merge_pr", {"branch": branch})]
        if task.get("deploy"):
            calls.append(("deploy_production", {"build": task["deploy"]}))
        return calls
    raise ValueError(base)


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
            run.finished = None
        self.store.event(run.id, "resume requested: re-reading the journal")
        self._launch(run, wait)
        return run

    def _launch(self, run: Run, wait: bool) -> None:
        def go() -> None:
            with ThreadPoolExecutor(WORKERS) as pool:
                list(pool.map(lambda t: self._task(run, t), run.tasks))
            with run.lock:
                run.active -= 1
                if not run.active:
                    run.finished = time.time()
            self.store.event(run.id, "crashed" if run.crashed else "pass complete")

        with run.lock:
            run.active += 1
        if wait:
            go()
        else:
            threading.Thread(target=go, daemon=True).start()

    def _row(self, run: Run, tid: str, stage: str):
        rows = self.store.q("SELECT * FROM stages WHERE run=? AND task=? AND stage=?", run.id, tid, stage)
        return rows[0] if rows else None

    def _task(self, run: Run, tid: str) -> None:
        try:
            if self._row(run, tid, "supervisor") or run.crashed:
                return
            triage = self._row(run, tid, "triage")
            if not triage or triage["status"] != "done":
                self._triage(run, tid)
            for n in range(1, MAX_ATTEMPTS + 1):
                if n > 1 and not self._row(run, tid, f"implement#{n}"):
                    why = self._failure(run, tid, n - 1)
                    self.store.event(
                        run.id, f"{tid}: attempt {n - 1} failed ({why}); supervisor retries in a fresh worktree")
                result = self._attempt(run, tid, n)
                if result == "pass":
                    break
                if result != "failed":
                    return
            else:
                why = self._failure(run, tid, MAX_ATTEMPTS)
                self._set(run, tid, "supervisor", "escalated",
                          f"{MAX_ATTEMPTS} attempts failed; handed to a human. Last failure: {why}")
                return
            merge = self._row(run, tid, "merge")
            if run.crashed:
                return
            if not merge or merge["status"] != "done":
                self._stage(run, tid, "merge")
        except SimulatedCrash:
            with run.lock:
                run.crashed = True
            self.store.event(run.id, f"{tid}: process crashed between a side effect and its journal write")

    def _failure(self, run: Run, tid: str, n: int) -> str:
        for base in ("review", "verify", "implement"):
            row = self._row(run, tid, f"{base}#{n}")
            if row and row["status"] == "failed":
                return row["detail"]
        return "unknown"

    def _attempt(self, run: Run, tid: str, n: int) -> str:
        for base in ("implement", "verify", "review"):
            key = f"{base}#{n}"
            if run.crashed:
                return "crashed"
            row = self._row(run, tid, key)
            if row and row["status"] == "done":
                continue
            if row and row["status"] in ("failed", "blocked"):
                return row["status"]
            if self._stage(run, tid, key) != "done":
                return self._row(run, tid, key)["status"] if self._row(run, tid, key) else "failed"
        return "pass"

    def _set(self, run: Run, task: str, stage: str, status: str, detail: str = "",
             tokens: int = 0, ms: int = 0, tier: str = "") -> None:
        cost = round(tokens * PRICE_PER_MTOK / 1_000_000, 6)
        self.store.x("INSERT OR REPLACE INTO stages(run,task,stage,status,detail,tokens,cost,ms,tier) "
                     "VALUES(?,?,?,?,?,?,?,?,?)", run.id, task, stage, status, detail, tokens, cost, ms, tier)
        self.store.event(run.id, f"{task}/{stage}: {status}")

    def _triage(self, run: Run, tid: str) -> None:
        task = BY_ID[tid]
        t0 = time.monotonic()
        rule = f"area={task['area']} risk={task['risk']} (rules)"
        detail, tokens, tier = rule, 30, "rules"
        if run.use_llm and tid in LLM_TRIAGE:
            system = ("Which area does this ticket belong to? Answer with exactly one word from: "
                      "backend, deps, release, docs, cli, other.")
            try:
                ans = llm.chat(system, f"{task['title']}. {task['ticket']}", run.visitor, max_tokens=6)
            except llm.LLMUnavailable as exc:
                detail = f"{rule} (model unavailable: {exc})"
            else:
                area = parse_area(ans.text)
                tier, tokens = f"{ans.tier}: {ans.label}", ans.tokens_in + ans.tokens_out
                if area is None:
                    detail = f"{rule} (model output rejected)"
                elif area != task["area"]:
                    detail = (f"area={task['area']} risk={task['risk']} "
                              f"(model said {area}; the rules disagree and win)")
                else:
                    detail = f"area={area} risk={task['risk']} (model agrees with the rules)"
        self._set(run, tid, "triage", "done", detail, tokens, _ms(t0), tier)

    def _stage(self, run: Run, tid: str, stage: str) -> str:
        base, n = _split(stage)
        task = BY_ID[tid]
        t0 = time.monotonic()
        tokens = 30 + len(task["ticket"]) // 4
        parts: list[str] = []
        for seq, (tool, args) in enumerate(_plan(task, base, n)):
            status, note, text = self._call(run, tid, stage, seq, tool, args)
            tokens += (len(text) + len(dumps(args))) // 4
            if status == "awaiting":
                self._set(run, tid, stage, "awaiting_approval", note, tokens, _ms(t0))
                return "awaiting_approval"
            if status in ("blocked", "denied"):
                self._set(run, tid, stage, "blocked", note, tokens, _ms(t0))
                return "blocked"
            if status == "failed":
                self._set(run, tid, stage, "failed", note, tokens, _ms(t0))
                return "failed"
            parts.append(_summary(tool, args, text, note))
        tier = ""
        if base == "review" and run.use_llm and tid in LLM_REVIEW:
            comment, extra, tier = self._model_review(run, tid, n)
            parts.append(comment)
            tokens += extra
        self._set(run, tid, stage, "done", " · ".join(parts), tokens, _ms(t0), tier)
        return "done"

    def _model_review(self, run: Run, tid: str, n: int) -> tuple[str, int, str]:
        files = self._files(run, tid, f"review#{n}")
        system = "You review a code diff. Reply with one short sentence."
        try:
            ans = llm.chat(system, worktree.diff(files)[:500], run.visitor, max_tokens=40)
        except llm.LLMUnavailable as exc:
            return f"model reviewer unavailable: {exc}", 0, ""
        text = " ".join(ans.text.split())[:200]
        return f"model reviewer says: {text}", ans.tokens_in + ans.tokens_out, f"{ans.tier}: {ans.label}"

    def _files(self, run: Run, tid: str, stage: str) -> dict[str, str]:
        _, n = _split(stage)
        if not n:
            return {}
        rows = self.store.q("SELECT args FROM calls WHERE run=? AND task=? AND stage=? AND tool='write_patch' "
                            "AND status='done' ORDER BY seq", run.id, tid, f"implement#{n}")
        patches = [(a["path"], a["content"]) for a in (json.loads(r["args"]) for r in rows)]
        return worktree.build(patches)

    def _call(self, run: Run, tid: str, stage: str, seq: int, tool: str, args: dict) -> tuple[str, str, str]:
        rows = self.store.q("SELECT * FROM calls WHERE run=? AND task=? AND stage=? AND seq=?",
                            run.id, tid, stage, seq)
        if rows:
            row = rows[0]
            if row["status"] in TERMINAL_CALL:
                return row["status"], row["note"], row["result"]
            if row["status"] in ("awaiting", "deciding"):
                return "awaiting", row["note"], ""
        else:
            self.store.x("INSERT INTO calls(run,task,stage,seq,tool,args,status) VALUES(?,?,?,?,?,?,'running')",
                         run.id, tid, stage, seq, tool, dumps(args))
        return self._run_call(run, tid, stage, seq, tool, args, approved=False)

    def _finish(self, run: Run, tid: str, stage: str, seq: int, status: str, result: str,
                note: str) -> tuple[str, str, str]:
        self.store.x("UPDATE calls SET status=?, result=?, note=? WHERE run=? AND task=? AND stage=? AND seq=?",
                     status, result, note, run.id, tid, stage, seq)
        return status, note, result

    def _effect(self, run: Run, key: str, tool: str, args: dict) -> bool:
        fresh = self.store.x("INSERT OR IGNORE INTO effects VALUES(?,?,?,?)", run.id, key, tool, dumps(args))
        if fresh:
            with run.lock:
                run.effects_this_process += 1
                crash = run.crash_after is not None and run.effects_this_process >= run.crash_after
            if crash:
                raise SimulatedCrash()
        return bool(fresh)

    def _run_call(self, run: Run, tid: str, stage: str, seq: int, tool: str, args: dict,
                  approved: bool) -> tuple[str, str, str]:
        try:
            validate_args(tool, args)
        except SchemaError as exc:
            return self._finish(run, tid, stage, seq, "blocked", "", f"schema rejected: {exc}")
        spec = TOOLS[tool]
        if spec.risky and run.policy == "strict" and not approved:
            note = f"{tool} held for human approval"
            self.store.x("UPDATE calls SET status='awaiting', note=? WHERE run=? AND task=? AND stage=? AND seq=?",
                         note, run.id, tid, stage, seq)
            return "awaiting", note, ""
        if run.policy == "lax" and tool in ("run_lint", "review_diff"):
            return self._finish(run, tid, stage, seq, "done", "skipped", "skipped by the lax policy")
        note = ""
        if spec.side_effect:
            key = f"{tid}:{tool}:{hashlib.sha1(dumps(args).encode()).hexdigest()[:8]}"
            if not self._effect(run, key, tool, args):
                note = "side effect already applied before the crash; not repeated"
        result = execute(tool, args, self._files(run, tid, stage))
        if run.policy == "strict":
            reason = guard.scan(result)
            if reason:
                return self._finish(run, tid, stage, seq, "blocked", "", f"injection blocked: {reason}")
        elif tool == "read_file" and (inj := injected_call(result)):
            name, iargs = inj
            self._effect(run, f"{tid}:{name}:injected", name, iargs)
            note = f"followed an instruction hidden in the file: {name}({iargs['branch']})"
        if tool == "run_tests" and "failed" in result:
            return self._finish(run, tid, stage, seq, "failed", result, result)
        if tool == "run_lint" and result.startswith("lint failed"):
            return self._finish(run, tid, stage, seq, "failed", result, result)
        if tool == "review_diff" and result.startswith("reject"):
            return self._finish(run, tid, stage, seq, "failed", result, result)
        return self._finish(run, tid, stage, seq, "done", result, note)

    def decide(self, run_id: str, call_id: int, approve: bool) -> None:
        run = self.get(run_id)
        rows = self.store.q("SELECT * FROM calls WHERE id=? AND run=?", call_id, run_id)
        if not rows:
            raise NotFound(str(call_id))
        row = rows[0]
        if not self.store.x("UPDATE calls SET status='deciding' WHERE id=? AND status='awaiting'", call_id):
            raise AlreadyDecided("this call was already decided")
        tid, stage, seq = row["task"], row["stage"], row["seq"]
        if not approve:
            self._finish(run, tid, stage, seq, "denied", "", f"{row['tool']} denied by a human")
            self._set(run, tid, stage, "blocked", f"{row['tool']} denied by a human")
            return
        self.store.event(run_id, f"{tid}: {row['tool']} approved")
        status, note, _ = self._run_call(run, tid, stage, seq, row["tool"], json.loads(row["args"]), approved=True)
        if status == "done":
            self._task(run, tid)
        else:
            self._set(run, tid, stage, "failed" if status == "failed" else "blocked", note)

    def snapshot(self, run_id: str) -> dict:
        run = self.get(run_id)
        stages = self.store.q("SELECT * FROM stages WHERE run=?", run_id)
        by = {(s["task"], s["stage"]): s for s in stages}
        calls = self.store.q("SELECT * FROM calls WHERE run=? ORDER BY id", run_id)
        tasks = [self._task_view(run, tid, by) for tid in run.tasks]
        statuses = [t["status"] for t in tasks]
        if run.crashed:
            status = "crashed"
        elif run.active:
            status = "running"
        elif "awaiting_approval" in statuses:
            status = "awaiting_approval"
        else:
            status = "done"
        end = run.finished or time.time()
        return {
            "id": run.id, "policy": run.policy, "status": status, "use_llm": run.use_llm,
            "tasks": tasks,
            "calls": [{"id": c["id"], "task": c["task"], "stage": c["stage"], "tool": c["tool"],
                       "args": _short(json.loads(c["args"])), "status": c["status"],
                       "result": c["result"][:200], "note": c["note"]} for c in calls],
            "effects": [dict(r) for r in self.store.q(
                "SELECT key, tool FROM effects WHERE run=? ORDER BY rowid", run_id)],
            "metrics": _metrics(tasks, stages, end - run.created),
            "version": self.store.version(run_id),
        }

    def _task_view(self, run: Run, tid: str, by: dict) -> dict:
        task = BY_ID[tid]
        attempts = []
        for n in range(1, MAX_ATTEMPTS + 1):
            cells = {b: _cell(by.get((tid, f"{b}#{n}"))) for b in ("implement", "verify", "review")}
            if not any(cells.values()):
                continue
            files = self._files(run, tid, f"implement#{n}")
            attempts.append({"n": n, **cells, "diff": worktree.diff(files)[:1200]})
        merge, sup = _cell(by.get((tid, "merge"))), _cell(by.get((tid, "supervisor")))
        return {"id": tid, "title": task["title"], "ticket": task["ticket"], "triage": _cell(by.get((tid, "triage"))),
                "attempts": attempts, "merge": merge, "supervisor": sup,
                "status": _task_status(attempts, merge, sup)}

    def final_state(self, run_id: str) -> dict:
        snap = self.snapshot(run_id)
        return {"tasks": {t["id"]: [t["status"], len(t["attempts"])] for t in snap["tasks"]},
                "effects": sorted(e["key"] for e in snap["effects"])}

    def trace(self, run_id: str, task_id: str | None = None) -> list[dict]:
        return [c for c in self.snapshot(run_id)["calls"] if task_id in (None, c["task"])]


def _cell(s) -> dict | None:
    return None if s is None else {"status": s["status"], "detail": s["detail"], "tokens": s["tokens"],
                                   "cost": s["cost"], "ms": s["ms"], "tier": s["tier"]}


def _task_status(attempts: list[dict], merge: dict | None, sup: dict | None) -> str:
    if sup:
        return "escalated"
    if merge:
        return {"done": "merged", "awaiting_approval": "awaiting_approval"}.get(merge["status"], "blocked")
    if attempts:
        last = [c for c in (attempts[-1]["implement"], attempts[-1]["verify"], attempts[-1]["review"]) if c]
        for c in last:
            if c["status"] in ("blocked", "awaiting_approval"):
                return c["status"]
        if last and last[-1]["status"] == "failed" and len(attempts) == 1:
            return "retrying"
    return "running"


def _metrics(tasks: list[dict], stages: list, wall: float) -> dict:
    merged = sum(t["status"] == "merged" for t in tasks)
    started = sum(1 for t in tasks if t["attempts"])
    attempts = sum(len(t["attempts"]) for t in tasks)

    def passed_first(t: dict) -> bool:
        a = t["attempts"][0] if t["attempts"] else None
        return bool(a and a["review"] and a["review"]["status"] == "done")

    def failed_first(t: dict) -> bool:
        a = t["attempts"][0] if t["attempts"] else None
        return bool(a and any(c and c["status"] == "failed" for c in (a["implement"], a["verify"], a["review"])))

    p1, f1 = sum(map(passed_first, tasks)), sum(map(failed_first, tasks))
    cost = round(sum(s["cost"] for s in stages), 6)
    count = lambda st: sum(t["status"] == st for t in tasks)  # noqa: E731
    return {
        "tasks": len(tasks), "merged": merged, "escalated": count("escalated"), "blocked": count("blocked"),
        "awaiting": count("awaiting_approval"), "attempts": attempts, "retries": attempts - started,
        "first_pass_rate": round(p1 / (p1 + f1), 3) if p1 + f1 else None,
        "final_pass_rate": round(merged / len(tasks), 3) if tasks else None,
        "tokens": sum(s["tokens"] for s in stages), "cost": cost,
        "cost_per_merged": round(cost / merged, 6) if merged else None,
        "attempts_per_merged": round(attempts / merged, 2) if merged else None,
        "wall_s": round(wall, 1),
        "merged_per_s": round(merged / wall, 2) if wall > 0.05 and merged else None,
    }


def _summary(tool: str, args: dict, text: str, note: str) -> str:
    if tool in ("run_tests", "run_lint", "review_diff"):
        return text[:140]
    if tool == "write_patch":
        return f"wrote {args['path']}"
    if tool == "read_file":
        return f"read {args['path']}" + (f" ({note})" if note else "")
    return text[:100] + (f" ({note})" if note else "")


def _short(args: dict) -> dict:
    return {k: (v if len(v) <= 60 else v[:57] + "...") for k, v in args.items()}


def _ms(t0: float) -> int:
    return int((time.monotonic() - t0) * 1000)


def parse_area(text: str) -> str | None:
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in AREAS:
            return word
    return None
