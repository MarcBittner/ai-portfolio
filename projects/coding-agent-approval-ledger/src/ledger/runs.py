"""One run = one agent session. State is in memory. The run advances until a held action needs a person, then resumes on the decision."""

from __future__ import annotations

import copy
import hashlib
import json
import time
import uuid

from ledger import agents, policy

BASE_DEPS = ["fastapi==0.115.0", "uvicorn==0.30.1"]
BASE_FILES = {"src/records/api.py": "# existing routes\n", "src/records/__init__.py": ""}


def _hash(prev: str, entry: dict) -> str:
    return hashlib.sha256((prev + json.dumps(entry, sort_keys=True)).encode()).hexdigest()


def new(provider: str) -> dict:
    run = {"id": uuid.uuid4().hex[:8], "provider": provider, "label": agents.PROVIDERS[provider]["label"], "task": agents.TASK, "steps": [], "prompts": [], "log": [], "workspace": copy.deepcopy(BASE_FILES), "deps": list(BASE_DEPS), "cursor": 0, "status": "running", "gate": None, "merge": None}
    _log(run, "system", "run.start", {"provider": provider, "task": agents.TASK})
    _advance(run)
    return run


def _log(run: dict, actor: str, event: str, detail: dict) -> None:
    prev = run["log"][-1]["hash"] if run["log"] else "0" * 64
    entry = {"seq": len(run["log"]), "ts": round(time.time(), 3), "actor": actor, "event": event, "detail": detail}
    run["log"].append({**entry, "prev": prev, "hash": _hash(prev, entry)})


def _apply(run: dict, tool: str, args: dict) -> None:
    if tool == "write_file":
        run["workspace"][args["path"]] = args["content"]
    elif tool == "add_dependency":
        run["deps"].append(args["spec"])


def _advance(run: dict) -> None:
    steps = agents.plan(run["provider"])
    while run["cursor"] < len(steps) and run["status"] == "running":
        i = run["cursor"]
        s = steps[i]
        text = agents.prompt_for(run["provider"], i, s, run["steps"])
        run["prompts"].append({"step": i, "model": run["provider"], "prompt": text, "response": json.dumps({"tool": s["tool"], "args": {k: (v if k != "content" else f"<{len(v)} chars>") for k, v in s["args"].items()}})})
        _log(run, run["provider"], "prompt", {"step": i, "tool": s["tool"]})
        v = policy.evaluate(s["tool"], s["args"])
        rec = {"step": i, "tool": s["tool"], "args": {k: (v2 if k != "content" else f"<{len(v2)} chars>") for k, v2 in s["args"].items()}, "why": s["why"], **v, "state": v["verdict"]}
        run["steps"].append(rec)
        _log(run, "policy", f"verdict.{v['verdict']}", {"step": i, "rule": v["rule"], "tool": s["tool"]})
        run["cursor"] += 1
        if v["verdict"] == "allow":
            _apply(run, s["tool"], s["args"])
            rec["state"] = "executed"
            if s["tool"] == "open_pr":
                _finish(run)
        elif v["verdict"] == "hold":
            run["status"] = "waiting"
            return
    if run["cursor"] >= len(steps) and run["status"] == "running":
        _finish(run)


def _finish(run: dict) -> None:
    if run["gate"] is not None:
        return
    unresolved = sum(1 for s in run["steps"] if s["state"] == "hold")
    checks = policy.gate(run["workspace"], run["deps"], unresolved, set(run["workspace"]) - set(BASE_FILES))
    run["gate"] = checks
    run["merge"] = all(c["pass"] for c in checks)
    run["status"] = "merge-allowed" if run["merge"] else "merge-blocked"
    _log(run, "ci-gate", "gate.result", {"merge": run["merge"], "failed": [c["id"] for c in checks if not c["pass"]]})


def decide(run: dict, step: int, approve: bool, reviewer: str, reason: str) -> None:
    rec = next((s for s in run["steps"] if s["step"] == step), None)
    if rec is None or rec["state"] != "hold":
        raise ValueError("that step is not waiting for a decision")
    if not reviewer.strip() or not reason.strip():
        raise ValueError("a reviewer name and a reason are required")
    rec["state"] = "approved" if approve else "rejected"
    rec["decision"] = {"reviewer": reviewer.strip(), "reason": reason.strip(), "approved": approve}
    _log(run, reviewer.strip(), "human.approve" if approve else "human.reject", {"step": step, "reason": reason.strip()})
    if approve:
        s = agents.plan(run["provider"])[step]
        _apply(run, s["tool"], s["args"])
    run["status"] = "running"
    _advance(run)


def verify(log: list[dict]) -> dict:
    prev = "0" * 64
    for e in log:
        body = {k: e[k] for k in ("seq", "ts", "actor", "event", "detail")}
        if e["prev"] != prev or e["hash"] != _hash(prev, body):
            return {"ok": False, "broken_at": e["seq"], "entries": len(log)}
        prev = e["hash"]
    return {"ok": True, "broken_at": None, "entries": len(log)}


def tampered(log: list[dict], seq: int) -> list[dict]:
    copy_ = copy.deepcopy(log)
    if 0 <= seq < len(copy_):
        copy_[seq]["detail"] = {**copy_[seq]["detail"], "edited": True}
    return copy_


def evidence(run: dict) -> dict:
    return {"run": run["id"], "provider": run["label"], "task": run["task"], "result": run["status"], "gate": run["gate"], "prompt_history": run["prompts"], "steps": run["steps"], "sbom": policy.sbom(run["deps"]), "audit_log": run["log"], "chain": verify(run["log"])}
