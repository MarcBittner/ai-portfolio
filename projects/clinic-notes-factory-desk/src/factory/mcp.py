"""A tool server that speaks the Model Context Protocol: JSON-RPC 2.0 with initialize, tools/list and tools/call."""

import hashlib
import json

from factory import canary, hcl, rules, world

PROTOCOL = "2025-06-18"


class ToolError(Exception):
    pass


def new_state():
    return {"proposal": None, "tests": None, "plan": None, "checks": None, "context": [], "approval": None, "canary": None}


def digest(proposal):
    return hashlib.sha256(world.changed_text(proposal).encode()).hexdigest()[:12]


def need(state, key, text):
    if not state[key]:
        raise ToolError(text)
    return state[key]


def after_config(state):
    return hcl.parse(world.changed_text(need(state, "proposal", "no change has been proposed yet")))


def get_alarm(state, args):
    now = world.replay(world.current_config())
    s = world.settings(world.current_config())
    return {"alarm": "visit-audio-oldest-message", "state": "ALARM", "meaning": "recordings wait too long to become notes", "threshold_seconds": s["threshold"], "fired_at_minute": now["alarm_fired_at_minute"], "data": "made up"}


def read_logs(state, args):
    kept = [{k: line[k] for k in world.SAFE_LOG_FIELDS if k in line} for line in world.RAW_LOG]
    withheld = sum(len(set(line) - set(world.SAFE_LOG_FIELDS)) for line in world.RAW_LOG)
    return {"lines": kept, "fields_withheld": withheld, "how": "only the fields " + ", ".join(world.SAFE_LOG_FIELDS) + " are passed on"}


def read_terraform(state, args):
    return {"file": "main.tf", "text": world.CURRENT}


def triage_alarm(state, args):
    s = world.settings(world.current_config())
    can = world.replay(world.current_config())["jobs_per_minute"]
    cause = "too few workers for the rush" if can < world.ARRIVALS_PER_MINUTE else "workers keep up; look elsewhere"
    return {"arriving_per_minute": world.ARRIVALS_PER_MINUTE, "finished_per_minute_at_ceiling": can, "worker_ceiling": s["max_workers"], "diagnosis": cause, "severity": "high: notes are late, none are lost"}


def make_plan(state, args):
    return {"goal": "each recording starts within 900 s", "steps": ["change main.tf", "run the team's tests", "read the plan", "check the rules", "ask a person", "send a small share of traffic and watch it"], "choices": sorted(world.PROPOSALS)}


def propose_change(state, args):
    key = args["proposal"]
    state.update(proposal=key, tests=None, plan=None, checks=None, approval=None, canary=None)
    return {"proposal": world.PROPOSALS[key]["title"], "diff": world.diff(key), "change_id": digest(key)}


def run_tests(state, args):
    state["tests"] = rules.team_tests(after_config(state))
    return {"tests": state["tests"], "passed": all(t["passed"] for t in state["tests"])}


def plan_terraform(state, args):
    state["plan"] = hcl.plan(world.current_config(), after_config(state))
    return {"changes": state["plan"], "made_by": "this page's parser, comparing two configurations; no terraform program ran"}


def check_policy(state, args):
    need(state, "plan", "make the plan first")
    state["checks"] = rules.check(world.current_config(), after_config(state), "\n".join(state["context"]))
    return {"checks": [{k: c[k] for k in ("rule", "passed", "found")} for c in state["checks"]], "passed": all(c["passed"] for c in state["checks"])}


def ready(state):
    tests = need(state, "tests", "the tests have not run")
    checks = need(state, "checks", "the rules have not been checked")
    stops = [t["test"] for t in tests if not t["passed"]] + [c["title"] for c in checks if not c["passed"]]
    if stops:
        raise ToolError("not offered to a person: " + "; ".join(stops))


def request_approval(state, args):
    ready(state)
    return {"status": "waiting for a person", "change_id": digest(state["proposal"])}


def approved(state):
    ready(state)
    a = state["approval"]
    if not a or a["decision"] != "approve" or a["change_id"] != digest(state["proposal"]):
        raise ToolError("no person has approved this change")
    return a


def deploy_canary(state, args):
    approved(state)
    state["canary"] = {"share_percent": args["share_percent"], "status": "running"}
    return {"status": "running", "share_percent": args["share_percent"], "where": "a model of traffic on this page; nothing is deployed"}


def watch_canary(state, args):
    approved(state)
    c = need(state, "canary", "no canary is running")
    c.update(canary.watch(world.settings(after_config(state))["image"], c["share_percent"]))
    return c


def roll_back(state, args):
    c = need(state, "canary", "no canary is running")
    c["status"] = "rolled back"
    return {"status": "rolled back", "all_traffic_on": world.settings(world.current_config())["image"], "configuration": "main.tf as it was before"}


NONE = {"type": "object", "properties": {}, "additionalProperties": False}


def one(name, values, kind="string"):
    return {"type": "object", "properties": {name: {"type": kind, "enum": values}}, "required": [name], "additionalProperties": False}


TOOLS = {
    "get_alarm": ("Read the alarm that is firing.", NONE, get_alarm),
    "read_logs": ("Read recent worker log lines, allowed fields only.", NONE, read_logs),
    "read_terraform": ("Read the Terraform configuration.", NONE, read_terraform),
    "triage_alarm": ("Compare arriving work with what the workers can finish.", NONE, triage_alarm),
    "make_plan": ("State the goal, the steps and the changes on offer.", NONE, make_plan),
    "propose_change": ("Apply one of the written changes to a copy of the configuration.", one("proposal", sorted(world.PROPOSALS)), propose_change),
    "run_tests": ("Run the team's tests on the changed configuration.", NONE, run_tests),
    "plan_terraform": ("Parse both configurations and list what would change.", NONE, plan_terraform),
    "check_policy": ("Check the plan against the written rules.", NONE, check_policy),
    "request_approval": ("Stop and ask a person. Refused while a test or rule fails.", NONE, request_approval),
    "deploy_canary": ("Send a small share of traffic to the change. Refused without a person's yes.", one("share_percent", [5, 10, 25], "integer"), deploy_canary),
    "watch_canary": ("Watch the error share of the canary.", NONE, watch_canary),
    "roll_back": ("Put all traffic back on the previous version.", NONE, roll_back),
}


def error(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def handle(state, message):
    """One JSON-RPC message in, one reply out; None for a notification."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return error(None, -32600, "not a JSON-RPC 2.0 request")
    mid, method, params = message.get("id"), message["method"], message.get("params") or {}
    if "id" not in message:
        return None
    if not isinstance(params, dict):
        return error(mid, -32602, "params must be an object")
    if method == "initialize":
        result = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}}, "serverInfo": {"name": "clinic-notes-factory", "version": "1.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": n, "description": d, "inputSchema": s} for n, (d, s, _) in TOOLS.items()]}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if not isinstance(name, str) or name not in TOOLS:
            return error(mid, -32602, "unknown tool")
        _, schema, fn = TOOLS[name]
        props = schema["properties"]
        if not isinstance(args, dict) or set(args) != set(props) or any(type(args[k]) is bool or type(args[k]) not in (str, int) or args[k] not in props[k]["enum"] for k in args):
            return error(mid, -32602, f"arguments of {name} do not match its inputSchema")
        try:
            data, failed = fn(state, args), False
        except ToolError as e:
            data, failed = {"refused": str(e)}, True
        text = json.dumps(data)
        state["context"].append(text)
        result = {"content": [{"type": "text", "text": text}], "structuredContent": data, "isError": failed}
    else:
        return error(mid, -32601, "method not found")
    return {"jsonrpc": "2.0", "id": mid, "result": result}
