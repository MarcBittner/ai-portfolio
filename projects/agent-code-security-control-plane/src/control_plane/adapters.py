"""The two doors an agent harness uses: a PreToolUse hook and an MCP server. Both call `Run.apply`."""
from __future__ import annotations

from control_plane.plane import Run

TOOLS = {
    "fs_write": ("Write a file in the workspace", {"path": "string", "content": "string"}),
    "shell_run": ("Run a shell command", {"command": "string"}),
    "net_fetch": ("Fetch a URL", {"url": "string"}),
    "dep_add": ("Add a dependency to requirements.txt", {"name": "string", "version": "string"}),
    "git_commit": ("Create a commit (dependency gate runs here)", {"message": "string"}),
}
HOOK_TOOLS = {"Write": "fs_write", "Bash": "shell_run", "WebFetch": "net_fetch"}


def tool_list() -> list[dict]:
    return [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": {k: {"type": t} for k, t in props.items()},
                                                          "required": list(props)}} for n, (d, props) in TOOLS.items()]


def _action(run: Run, tool: str, args: dict) -> dict:
    return {"id": f"x{run.count + 1:02d}", "tool": tool, "args": args, "note": ""}


def hook_action(body: dict) -> tuple[str, dict] | None:
    tool = HOOK_TOOLS.get(body.get("tool_name", ""))
    inp = body.get("tool_input") or {}
    if tool == "fs_write" and {"file_path", "content"} <= inp.keys():
        return tool, {"path": inp["file_path"], "content": inp["content"]}
    if tool == "shell_run" and "command" in inp:
        return tool, {"command": inp["command"]}
    if tool == "net_fetch" and "url" in inp:
        return tool, {"url": inp["url"]}
    return None


def hook_response(run: Run, body: dict) -> dict:
    mapped = hook_action(body)
    if mapped is None:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                       "permissionDecisionReason": "tool or input shape is not covered by the control plane"}}
    tool, args = mapped
    entry = run.apply(_action(run, tool, args), via="hook")
    out = {"hookEventName": "PreToolUse", "permissionDecisionReason": entry["reason"], "trail_hash": entry["hash"]}
    if entry["decision"] == "block":
        return {"hookSpecificOutput": out | {"permissionDecision": "deny"}}
    if entry["decision"] == "fix" and tool == "fs_write":
        fixed = run.files.get(_rel(args["path"]), args["content"])
        return {"hookSpecificOutput": out | {"permissionDecision": "allow", "updatedInput": {"file_path": args["path"], "content": fixed}}}
    return {"hookSpecificOutput": out | {"permissionDecision": "allow"}}


def _rel(path: str) -> str:
    return path.removeprefix("/workspace/")


def mcp_call(run: Run, msg: dict) -> dict | None:
    method, rid, params = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if rid is None:
        return None
    if method == "initialize":
        result = {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "control-plane", "version": "0.1.0"}}
    elif method == "tools/list":
        result = {"tools": tool_list()}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in TOOLS or not set(TOOLS[name][1]) <= set(args):
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": f"bad tool or arguments: {name}"}}
        e = run.apply(_action(run, name, args), via="mcp")
        text = f"{e['decision']}: {e['reason']} (trail {e['hash']})"
        result = {"content": [{"type": "text", "text": text}], "isError": e["decision"] == "block"}
    else:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}
