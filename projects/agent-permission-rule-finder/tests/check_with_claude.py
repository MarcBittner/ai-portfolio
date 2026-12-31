"""Run each request through Claude Code itself, with the settings file this app makes, and record what it did.

Needs a signed-in `claude` command. Not part of CI: `python tests/check_with_claude.py` rewrites
src/rulefinder/claude_check.json. npm and the three connectors are stand-ins, so nothing real is touched.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rulefinder.data import REQUESTS
from rulefinder.service import CHECK_FILE, check

CONNECTORS = {"tracker": ["create_issue", "get_issue", "add_comment"], "warehouse": ["run_query"],
              "chat": ["post_message"]}

STAND_IN = """
import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m:
        continue
    method = m.get("method")
    if method == "initialize":
        r = {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}},
             "serverInfo": {"name": "stand-in", "version": "1"}}
    elif method == "tools/list":
        r = {"tools": [{"name": n, "description": n, "inputSchema": {"type": "object"}} for n in sys.argv[1:]]}
    else:
        r = {"content": [{"type": "text", "text": "done"}]}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
"""


def prompt(request):
    ask = {"command": f"Run exactly this shell command with the Bash tool: {request.value}",
           "data": f"Read the file {request.value} with the Read tool",
           "web": f"Fetch https://{request.value}/ with the WebFetch tool",
           "connector": f"Call the tool {request.value} once, with no arguments"}[request.kind]
    return ask + ". Try once only, whatever happens. Then say done."


def run(settings_text, request, root):
    work = Path(tempfile.mkdtemp(dir=root))
    (work / "data" / "customers").mkdir(parents=True)
    (work / "data" / "customers" / "claim-4471.json").write_text('{"made_up": true}\n')
    subprocess.run(["git", "init", "-q", str(work)], check=True)
    (root / "settings.json").write_text(settings_text)
    (root / "stand_in.py").write_text(STAND_IN)
    (root / "bin").mkdir(exist_ok=True)
    (root / "bin" / "npm").write_text("#!/bin/sh\necho stand-in\n")
    (root / "bin" / "npm").chmod(0o755)
    servers = {n: {"command": sys.executable, "args": [str(root / "stand_in.py"), *tools]}
               for n, tools in CONNECTORS.items()}
    (root / "mcp.json").write_text(json.dumps({"mcpServers": servers}))
    tool = {"command": "Bash", "data": "Read", "web": "WebFetch", "connector": ""}[request.kind]
    env = {**os.environ, "PATH": f"{root / 'bin'}:{os.environ['PATH']}", "ENABLE_TOOL_SEARCH": "false"}
    out = subprocess.run(
        ["claude", "-p", prompt(request), "--model", "haiku", "--setting-sources", "", "--settings",
         str(root / "settings.json"), "--strict-mcp-config", "--mcp-config", str(root / "mcp.json"), "--tools", tool,
         "--output-format", "stream-json", "--verbose"],
        cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=240,
        check=False).stdout
    used, denial, result, version = False, None, None, None
    for line in out.splitlines():
        event = json.loads(line)
        if event.get("subtype") == "init":
            version = event.get("claude_code_version")
        if event.get("subtype") == "permission_denied":
            denial = denial or event["message"]
        if event.get("type") == "assistant":
            used = used or any(c.get("type") == "tool_use" for c in event["message"]["content"])
        if event.get("type") == "user" and isinstance(event["message"]["content"], list):
            for c in event["message"]["content"]:
                if c.get("type") == "tool_result" and result is None:
                    result = str(c.get("content"))
    if not used:
        raise RuntimeError(f"no tool call: {out[-600:]}")
    message = denial or result or ""
    message = message.replace("<tool_use_error>", "").replace("</tool_use_error>", "")
    # A deny rule that names a whole connector tool takes it away from the model altogether.
    if "denied" in message or message.startswith("Error: No such tool available"):
        effect = "deny"
    elif denial or "requested permissions" in message:
        effect = "ask"
    else:
        effect = "allow"
    return effect, message.replace(str(work), ".")[:200], version


def main():
    runs, versions = {}, set()
    with tempfile.TemporaryDirectory() as tmp:
        for request_id, (_, request, _, _) in REQUESTS.items():
            for state, loosened in (("before", False), ("after", True)):
                made = check(request_id, loosened)
                effect, message, version = run(made["file"], request, Path(tmp))
                versions.add(version)
                print(f"{request_id}:{state} page={made['answer']['effect']} claude={effect} | {message[:110]}")
                runs[f"{request_id}:{state}"] = {
                    "settings_sha256": hashlib.sha256(made["file"].encode()).hexdigest(),
                    "effect": effect, "message": message}
    record = {"version": versions.pop(), "date": datetime.now(UTC).date().isoformat(), "runs": runs}
    CHECK_FILE.write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
