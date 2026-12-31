"""The loop. Written steps stand where a model would choose the next tool; the limits are checked before each call."""

import json

from factory import mcp

PRICE_IN, PRICE_OUT = 3.0, 15.0
STEPS = ["get_alarm", "read_logs", "read_terraform", "triage_alarm", "make_plan", "propose_change", "run_tests", "plan_terraform", "check_policy", "request_approval"]
SYSTEM = "You keep a clinic-notes product running. Use the tools. Stop and ask a person before anything reaches traffic."


def tokens(text):
    return (len(text) + 3) // 4


def call(run, state, name, args, actor, cost=0.0):
    request = {"jsonrpc": "2.0", "id": len(run["calls"]) + 1, "method": "tools/call", "params": {"name": name, "arguments": args}}
    reply = mcp.handle(state, json.loads(json.dumps(request)))
    result = reply["result"]
    run["calls"].append({"step": len(run["calls"]) + 1, "tool": name, "actor": actor, "cost_dollars": round(cost, 6), "refused": result["isError"], "request": request, "response": reply})
    return result


def start(state, proposal, max_steps, max_cents):
    state.clear()
    state.update(mcp.new_state())
    run = {"proposal": proposal, "max_steps": max_steps, "max_cents": max_cents, "calls": [], "spent_dollars": 0.0, "status": None, "why": None}
    for name in STEPS:
        args = {"proposal": proposal} if name == "propose_change" else {}
        if len(run["calls"]) >= max_steps:
            run.update(status="stopped by the step limit", why=f"{max_steps} calls were made; the next one, {name}, was not sent.")
            return run
        context = SYSTEM + "".join(state["context"])
        cost = (tokens(context) * PRICE_IN + tokens(name + json.dumps(args)) * PRICE_OUT) / 1e6
        if (run["spent_dollars"] + cost) * 100 > max_cents:
            run.update(status="stopped by the spending limit", why=f"{name} would cost {cost * 100:.2f} cents, which takes the run past {max_cents} cents, so it was not sent.")
            return run
        run["spent_dollars"] = round(run["spent_dollars"] + cost, 6)
        result = call(run, state, name, args, "written step (where a model would be)", cost)
        if result["isError"]:
            run.update(status="stopped by a check", why=result["structuredContent"]["refused"])
            return run
    run.update(status="waiting for a person", why="All tests and rules passed. Nothing moves until a person says yes.")
    return run


def decide(run, state, name, decision, share):
    state["approval"] = {"name": name, "decision": decision, "change_id": mcp.digest(state["proposal"])}
    if decision != "approve":
        run.update(status="declined by a person", why=f"{name} said no. Nothing was sent anywhere.")
        return run
    watcher = "canary watcher (written rule)"
    call(run, state, "deploy_canary", {"share_percent": share}, watcher)
    seen = call(run, state, "watch_canary", {}, watcher)["structuredContent"]
    last = seen["rows"][-1]
    summary = f"{last['errors']} errors in {last['jobs']} jobs ({last['error_percent']}%) by minute {last['minute']}; the limit is {seen['limit_percent']}%."
    if seen["status"] == "over the limit":
        call(run, state, "roll_back", {}, watcher)
        run.update(status="rolled back by itself", why=summary)
    else:
        state["canary"]["status"] = "kept"
        run.update(status="canary passed", why=summary + " In this page's model the change takes the rest of the traffic.")
    return run
