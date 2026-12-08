"""Runs a resolved workflow over one claim and records every step. Pausing and resuming keeps the same context."""

from . import classify
from .tools import APPEALABLE, TOOLS, validate_workflow


def new_run(run_id: str, claim: dict, steps: list[dict], submitted: dict, visitor: str, bad_model: bool) -> dict:
    errs = validate_workflow(steps)
    if errs:
        raise ValueError("; ".join(errs))
    cls = classify.classify(claim["carc"], claim["remark"], visitor)
    ctx = {"claim": claim, "category": cls["category"], "submitted": submitted, "visitor": visitor, "bad_model": bad_model}
    run = {"id": run_id, "claim": claim["id"], "steps": steps, "ctx": ctx, "idx": 0, "outcome": "running", "reason": "",
           "trace": [{"tool": "classify_denial", "status": "ok",
                      "note": f"{claim['carc']} is {cls['category']} ({cls['source']})", "params": {}}],
           "classification": cls}
    if cls["category"] not in APPEALABLE:
        why = {"duplicate": "duplicate of a paid claim: nothing to appeal",
               "bundling": "bundled line: payer policy review needed, not an appeal",
               "other": "category unknown: a person triages it"}[cls["category"]]
        run["trace"].append({"tool": "route", "status": "stop", "note": why, "params": {}})
        run.update(outcome="stopped", reason=why, idx=len(steps))
    return run


def advance(run: dict) -> dict:
    ctx = run["ctx"]
    while run["outcome"] == "running" and run["idx"] < len(run["steps"]):
        step = run["steps"][run["idx"]]
        tool = TOOLS[step["tool"]]
        params = {k: p.default for k, p in tool.params.items()} | step.get("params", {})
        row = {"tool": tool.name, "params": params}
        if tool.applies and ctx["category"] not in tool.applies:
            row.update(status="skip", note=f"not used for {ctx['category'].replace('_', ' ')} denials")
        else:
            r = tool.run(ctx, **params)
            row.update(status=r.status, note=r.note, data=r.data)
            if r.status == "stop":
                run.update(outcome="stopped", reason=r.note)
            elif r.status == "pause":
                run.update(outcome="awaiting_approval", reason=r.note)
                run["trace"].append(row)
                return run
        run["trace"].append(row)
        run["idx"] += 1
    if run["outcome"] == "running":
        run["outcome"] = "done"
        run["reason"] = "all steps completed"
    return run


def signature(run: dict) -> list:
    return [(t["tool"], t["status"]) for t in run["trace"]] + [run["outcome"]]
