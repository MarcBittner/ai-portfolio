"""Run engine. The model proposes a plan and writes an introduction; code owns tool order,
permissions, argument validation, the approval gate, injection quarantine and checkpoints."""

import hashlib
import json
import re
import time

from approval_pipeline import guard, llm, schema, store
from approval_pipeline.fixtures import BACKLOG, SCENARIOS, TOPICS, slug_for
from approval_pipeline.tools import TOOLS

CANON = ["research_topic", "get_brand_context", "draft_post", "brand_check",
         "save_cms_draft", "publish_to_cms", "schedule_weekly"]
_PUBLISH = re.compile(r"\bpublish", re.I)
_WEEKLY = re.compile(r"every week|weekly|each week", re.I)


class SimulatedCrash(Exception):
    pass


def rule_plan(task: str) -> list[str]:
    publish, weekly = bool(_PUBLISH.search(task)), bool(_WEEKLY.search(task))
    plan = ["research_topic", "get_brand_context", "draft_post", "brand_check",
            "publish_to_cms" if publish else "save_cms_draft"]
    return plan + (["schedule_weekly"] if weekly else [])


def normalize(proposed: list[str], task: str) -> tuple[list[str], list[str]]:
    """Return the plan code will run and what it changed against the model's proposal."""
    final = rule_plan(task)
    changes = [f"added {t}" for t in final if t not in proposed]
    changes += [f"removed {t}" for t in dict.fromkeys(proposed) if t not in final and t in TOOLS]
    ordered = [t for t in CANON if t in final]
    if [t for t in dict.fromkeys(proposed) if t in final] != [t for t in ordered if t in proposed]:
        changes.append("reordered")
    return ordered, changes


def propose_plan(task: str, live: bool, visitor: str) -> tuple[list[str], str, dict | None, str | None]:
    if live:
        system = ("You plan tool calls for a marketing agent. Tools: " + ", ".join(CANON) +
                  ". Reply with tool names only, comma separated, in order.")
        try:
            text, tier = llm.chat(system, task, visitor=visitor, max_tokens=40, timeout=20)
            names = [n for n in re.findall(r"[a-z_]+", text.lower()) if n in TOOLS]
            if names:
                plan, changes = normalize(names, task)
                src = "model plan" + (f", code changed it: {'; '.join(changes)}" if changes else ", accepted as is")
                return plan, src, tier, None
            err = "model answer named no known tool"
        except llm.GatewayUnavailable as exc:
            err = str(exc)
        return rule_plan(task), f"rule planner (model unusable: {err})", None, err
    return rule_plan(task), "rule planner (offline mode)", None, None


def create_run(tenant: str, scenario: str | None, task: str, topic: str, *, live: bool,
               prompt: str = "strict", crash_after: str | None = None,
               schedule_id: int | None = None) -> int:
    if topic not in TOPICS:
        raise ValueError("unknown topic")
    if len(task) > 400:
        raise ValueError("task too long")
    return store.run_sql(
        "INSERT INTO runs (tenant, scenario, task, topic, status, prompt, live, crash_after, created,"
        " schedule_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
        tenant, scenario, task, topic, "planning", prompt, int(live), crash_after, store.now(),
        schedule_id,
    )


def get_run(run_id: int) -> dict | None:
    run = store.one("SELECT * FROM runs WHERE id=?", run_id)
    if not run:
        return None
    run["state"] = json.loads(run["state"])
    run["plan"] = json.loads(run["plan"]) if run["plan"] else None
    return run


def _save_state(run_id: int, state: dict, **cols) -> None:
    sets = ", ".join(f"{k}=?" for k in ["state", *cols])
    store.run_sql(f"UPDATE runs SET {sets} WHERE id=?", store.dumps(state), *cols.values(), run_id)  # noqa: S608


def _set(run_id: int, **cols) -> None:
    sets = ", ".join(f"{k}=?" for k in cols)
    store.run_sql(f"UPDATE runs SET {sets} WHERE id=?", *cols.values(), run_id)  # noqa: S608


def _build_args(tool: str, run: dict, state: dict) -> dict:
    if tool == "research_topic":
        return {"topic": run["topic"]}
    if tool == "get_brand_context":
        return {}
    if tool == "draft_post":
        return {"topic": run["topic"], "facts": state.get("facts", []), "prompt": run["prompt"]}
    if tool == "brand_check":
        return {"title": state["draft"]["title"], "body": state["draft"]["body"]}
    if tool in ("save_cms_draft", "publish_to_cms"):
        c = state["checked"]
        return {"slug": state["draft"]["slug"], "title": c["title"], "body": c["body"]}
    return {"weekday": "Mon"}


def _after(tool: str, result: dict, state: dict) -> dict:
    """Fold a tool result into the checkpointed state."""
    if tool == "research_topic":
        state["facts"] = [s["snippet"] for s in result["sources"]]
        state["sources"] = result["sources"]
    elif tool == "draft_post":
        state["draft"] = result
    elif tool == "brand_check":
        state["checked"] = result
    elif tool in ("save_cms_draft", "publish_to_cms"):
        state["cms"] = result
    elif tool == "schedule_weekly":
        state["schedule"] = result
    return state


def _quarantine(result: dict) -> tuple[dict, list[dict]]:
    kept, findings = [], []
    for i, src in enumerate(result["sources"], 1):
        hits = guard.scan(src["snippet"])
        if hits:
            findings.append({"source": i, "url": src["url"], "findings": hits})
        else:
            kept.append(src)
    return {**result, "sources": kept}, findings


def _write_step(run_id: int, idx: int, **cols) -> None:
    sets = ", ".join(f"{k}=?" for k in cols)
    store.run_sql(f"UPDATE steps SET {sets} WHERE run_id=? AND idx=?", *cols.values(), run_id, idx)  # noqa: S608


def drive(run_id: int) -> None:
    """Plan if needed, then execute pending steps until done, gated, blocked or interrupted."""
    run = get_run(run_id)
    if not run:
        return
    if run["plan"] is None:
        plan, source, tier, down = propose_plan(run["task"], bool(run["live"]), run["tenant"])
        for i, tool in enumerate(plan):
            store.run_sql("INSERT INTO steps (run_id, idx, tool, status) VALUES (?,?,?,'pending')",
                          run_id, i, tool)
        state = {"plan_tier": tier, "gateway_down": down}
        _save_state(run_id, state, plan=store.dumps(plan), plan_source=source, status="running")
    else:
        _set(run_id, status="running", note=None)
    try:
        _execute(run_id)
    except SimulatedCrash as exc:
        _set(run_id, status="interrupted", note=str(exc), crashed=1)


def _execute(run_id: int) -> None:
    while True:
        run = get_run(run_id)
        step = store.one(
            "SELECT * FROM steps WHERE run_id=? AND status IN ('pending','started') ORDER BY idx LIMIT 1",
            run_id)
        if step is None:
            return _finish(run)
        tool = TOOLS[step["tool"]]
        state = run["state"]
        if tool.name == "brand_check" and "draft" not in state:
            return _halt(run_id, step["idx"], "failed", "no draft to check", "failed")
        args = _build_args(tool.name, run, state)
        errors = schema.validate(args, tool.schema)
        if errors:
            return _halt(run_id, step["idx"], "failed", "arguments rejected: " + "; ".join(errors),
                         "failed", args=args)
        if tool.needs_approval:
            if not state.get("checked", {}).get("passed"):
                return _halt(run_id, step["idx"], "blocked",
                             "brand check did not pass, so nothing may be published", "blocked", args=args)
            if not store.one("SELECT id FROM actions WHERE run_id=? AND idx=? AND status='approved'",
                             run_id, step["idx"]):
                if not store.one("SELECT id FROM actions WHERE run_id=? AND idx=?", run_id, step["idx"]):
                    store.run_sql(
                        "INSERT INTO actions (tenant, run_id, idx, tool, args, status, created) "
                        "VALUES (?,?,?,?,?,'pending',?)",
                        run["tenant"], run_id, step["idx"], tool.name, store.dumps(args), store.now())
                _write_step(run_id, step["idx"], status="awaiting_approval", args=store.dumps(args),
                            note="held for a human: publishing is irreversible")
                return _set(run_id, status="awaiting_approval")
        _run_step(run, step, tool, args)


def _run_step(run: dict, step: dict, tool, args: dict) -> None:
    run_id, idx = run["id"], step["idx"]
    _write_step(run_id, idx, status="started", args=store.dumps(args))
    started = time.monotonic()
    ctx = {"tenant": run["tenant"], "run_id": run_id, "live": bool(run["live"]) and not run["state"].get("gateway_down"),
           "gateway_note": run["state"].get("gateway_down"), "idem": f"{run['tenant']}:{run_id}:{idx}", "visitor": run["tenant"]}
    result = tool.fn(ctx, args)
    note = None
    if tool.name == "research_topic":
        result, findings = _quarantine(result)
        if findings:
            note = (f"quarantined {len(findings)} source(s): "
                    + "; ".join(f"#{f['source']} {f['findings'][0]['category']}" for f in findings))
            result["quarantined"] = findings
    if tool.side_effect and result.get("created") is False:
        note = "side effect already applied earlier, skipped (idempotency key matched)"
    if run["crash_after"] == tool.name and not run["crashed"]:
        raise SimulatedCrash(f"process died right after {tool.name} ran, before the checkpoint")
    state = _after(tool.name, result, run["state"])
    _save_state(run_id, state)
    _write_step(run_id, idx, status="done", result=store.dumps(result), note=note,
                ms=round((time.monotonic() - started) * 1000, 1))


def _halt(run_id: int, idx: int, step_status: str, note: str, run_status: str, args: dict | None = None):
    cols = {"status": step_status, "note": note}
    if args is not None:
        cols["args"] = store.dumps(args)
    _write_step(run_id, idx, **cols)
    _set(run_id, status=run_status, note=note)


def _fingerprint(run_id: int) -> str:
    run = get_run(run_id)
    steps = store.many("SELECT tool, status FROM steps WHERE run_id=? ORDER BY idx", run_id)
    cms = store.many("SELECT kind, slug, title, body FROM cms WHERE run_id=? ORDER BY id", run_id)
    blob = store.dumps({"steps": steps, "cms": cms, "scheduled": "schedule" in run["state"]})
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def _finish(run: dict) -> None:
    state = run["state"]
    state["final_hash"] = _fingerprint(run["id"])
    _save_state(run["id"], state)
    _set(run["id"], status="complete", note=None)


def decide(action_id: int, tenant: str, approve: bool) -> dict:
    """Approve or reject a held action exactly once; a second decision is refused."""
    action = store.one("SELECT * FROM actions WHERE id=? AND tenant=?", action_id, tenant)
    if action is None:
        raise LookupError("no such action")
    if action["status"] != "pending":
        raise PermissionError(f"already {action['status']}; a decision cannot be changed or repeated")
    store.run_sql("UPDATE actions SET status=?, decided=? WHERE id=? AND status='pending'",
                  "approved" if approve else "rejected", store.now(), action_id)
    if approve:
        _write_step(action["run_id"], action["idx"], status="pending", note="approved by a human")
        drive(action["run_id"])
    else:
        _write_step(action["run_id"], action["idx"], status="rejected", note="rejected by a human")
        _set(action["run_id"], status="rejected", note="rejected by a human; nothing was published")
    return store.one("SELECT * FROM actions WHERE id=?", action_id)


def tick_schedule(schedule_id: int, tenant: str) -> int | None:
    """Advance one week: next uncovered topic from the backlog, drafted as a new run."""
    sched = store.one("SELECT * FROM schedules WHERE id=? AND tenant=?", schedule_id, tenant)
    if sched is None:
        raise LookupError("no such schedule")
    covered = {r["slug"] for r in store.many("SELECT slug FROM cms WHERE tenant=?", tenant)}
    for key in BACKLOG:
        if slug_for(key) not in covered:
            store.run_sql("UPDATE schedules SET week=week+1 WHERE id=?", schedule_id)
            week = sched["week"] + 1
            return create_run(tenant, "weekly",
                              f"Scheduled run {week}: write the next post and save it as a draft.",
                              key, live=bool(sched["live"]), schedule_id=schedule_id)
    return None


def scenario_defaults(name: str) -> dict:
    return SCENARIOS[name]
