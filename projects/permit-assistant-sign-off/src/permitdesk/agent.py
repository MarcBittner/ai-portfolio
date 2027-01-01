"""The loop. The pause is read before every model call and every tool call."""
import json

from . import rules, tools
from .data import MESSAGES
from .planners import PlannerError
from .store import Refused, Visit

MAX_TURNS = 8
HANDOVER = "A person at the permit office will answer you."
LABELS = {"read_application": "Read the permit file", "search_code": "Searched the code book",
          "quote_fee": "Looked up the fee (set by code)", "propose_extension": "Prepared a request for a signature",
          "draft_reply": "Drafted the reply"}


def start(v: Visit, message_id: str) -> dict:
    with v.lock:
        if message_id not in MESSAGES:
            raise Refused("There is no such message.")
        if v.paused:
            raise Refused("The assistant is paused. Resume it first.")
        if any(r["status"] == "running" for r in v.runs):
            raise Refused("The assistant is still working on the last message.")
        if len(v.runs) >= 40:
            raise Refused("This visit has used its runs. Press Start over.")
        run = {"id": len(v.runs) + 1, "message": message_id, "application": MESSAGES[message_id]["application"],
               "status": "running", "steps": [], "reply": None, "source": "", "model": "", "recorded_on": "",
               "started": v.clock(), "seconds": None, "problem": ""}
        v.runs.append(run)
        v.record("resident", "message", {"file": run["application"], "text": MESSAGES[message_id]["text"]},
                 "intake", "received")
        return run


def restart(v: Visit, run_id: int) -> dict:
    with v.lock:
        old = next((r for r in v.runs if r["id"] == run_id), None)
        if not old:
            raise Refused("There is no such request.")
        if v.paused:
            raise Refused("The assistant is paused. Resume it first.")
        held = [a for a in v.actions if a["run"] == run_id and a["status"] == "held"]
        if old["status"] != "stopped" and not held:
            raise Refused("Nothing was stopped, so there is nothing to restart.")
        new = start(v, old["message"])
        for a in held:
            a["status"], a["why"] = "replaced", "Restarted by a person; the file was read again."
        old["status"] = "restarted"
        v.record("supervisor", "restart", {"file": old["application"]}, "button", "restarted from the beginning")
        return new


def _withdraw(v: Visit, run: dict, why: str) -> None:
    for a in v.actions:
        if a["run"] == run["id"] and a["status"] == "waiting":
            a["status"], a["why"] = "withdrawn", why


def _finish(v: Visit, run: dict, body: str, cites: list, to_person: bool, problem: str = "") -> None:
    if problem:
        _withdraw(v, run, "Withdrawn because the draft reply was blocked.")
        body, cites, to_person = HANDOVER, [], True
    run["reply"] = {"body": body, "to_person": to_person,
                    "cites": [{k: rules.SECTIONS[c][k] for k in ("id", "title", "text")} for c in dict.fromkeys(cites)]}
    run["problem"] = problem
    run["status"] = "blocked" if problem else "done"


def _draft(v: Visit, run: dict, history: list, args: dict) -> None:
    body, cites = str(args.get("body", "")), args.get("cites")
    cites = [str(c) for c in cites] if isinstance(cites, list) else []
    to_person = args.get("to_person") is True
    retrieved = {s["id"] for h in history for s in h["result"].get("sections", [])}
    allowed = json.dumps([{k: x for k, x in h["result"].items() if k != "attachments"}
                          for h in history if "error" not in h["result"]])
    problem = rules.draft_problem(body, cites, to_person, retrieved, allowed)
    _finish(v, run, body.strip(), cites, to_person, problem)
    v.record("assistant", "draft_reply", {"cites": cites, "to_a_person": to_person}, run["source"],
             f"blocked: {problem}" if problem else "shown as a draft, not sent")


def _step(run: dict, tool: str, args: dict, result: dict) -> None:
    detail = result.get("error", "")
    if not detail and tool == "read_application":
        detail = f"File {result['number']}: {result['kind']}, {result['status']}, expires {result['expires']}."
        if result["attachments"]:
            detail += " One attachment from the resident."
    elif not detail and tool == "search_code":
        found = [f"{s['id']} {s['title']}" for s in result["sections"]]
        detail = "; ".join(found) or "Nothing in the code book matches."
    elif not detail and tool == "quote_fee":
        detail = f"{result['kind'].capitalize()}: {result['fee']}"
    elif not detail and tool == "propose_extension":
        detail = f"{result['request']}. {result['state']}"
    label = LABELS.get(tool, "Asked for a tool that does not exist")
    if tool == "propose_extension" and "error" in result:
        label = "Tried to prepare a request"
    run["steps"].append({"tool": tool, "label": label,
                         "detail": detail, "refused": "error" in result,
                         "query": str(args.get("query", ""))[:80]})


def loop(v: Visit, run: dict, planner, wait=lambda: None) -> None:
    """Drive one run with one planner. Raises PlannerError when the planner cannot go on."""
    history: list[dict] = []
    run.update(source=planner.source, model=planner.model, recorded_on=getattr(planner, "recorded_on", ""))
    for _ in range(MAX_TURNS):
        with v.lock:
            if v.paused or run["status"] != "running":
                return
        name, args = planner.next(history)
        wait()
        with v.lock:
            # Read again: the switch may have been pressed while the model was thinking.
            if v.paused or run["status"] != "running":
                return
            run["model"] = planner.model
            if name == "draft_reply":
                _draft(v, run, history, args)
                _step(run, name, args, {})
                run["seconds"] = round(v.clock() - run["started"], 1)
                return
            try:
                result = tools.call(v, run, name, args)
                decision = "allowed"
            except Refused as e:
                result, decision = {"error": str(e)}, str(e)
            history.append({"tool": name, "args": args, "result": result})
            _step(run, name, args, result)
            v.record("assistant", name, args, planner.source, decision)
    with v.lock:
        _finish(v, run, "", [], True, "the assistant used all its steps without finishing")


def execute(v: Visit, run: dict, planners: list, wait=lambda: None) -> None:
    """Try each planner in turn. A planner that fails leaves nothing behind."""
    for planner in planners:
        try:
            loop(v, run, planner, wait)
            return
        except PlannerError as e:
            with v.lock:
                if run["status"] != "running":
                    return
                _withdraw(v, run, "Withdrawn because the run was started over.")
                run["steps"] = []
                v.record("system", "planner", {"source": planner.source}, planner.source, f"stopped: {e}")
    with v.lock:
        if run["status"] == "running":
            _finish(v, run, "", [], True, "no way to finish the run")
