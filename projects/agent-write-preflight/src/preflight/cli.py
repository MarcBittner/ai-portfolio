"""preflight check: the report in a pipeline. preflight gate: the MCP gate in front of a development instance."""
import argparse
import hashlib
import json
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from .exportxml import ExportError
from .report import check
from .tools import ToolError

FAIL = {"skipped-rule": lambda t: t["skipped"], "side-effect": lambda t: t["sets_off"],
        "unread": lambda t: any(u["blocking"] for u in t["unread"]),
        "do-not-connect": lambda t: t["verdict"] == "do not connect"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="preflight", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    c = commands.add_parser("check", help="read an export and a tool list, print the report")
    c.add_argument("--update-set", required=True, type=Path)
    c.add_argument("--tools", required=True, type=Path)
    c.add_argument("--account-roles", default="", help="roles of the account behind the agent, with commas")
    c.add_argument("--fail-on", action="append", default=[], choices=list(FAIL), help="exit 1 on this; repeatable")
    c.add_argument("--bindings", type=Path, help='JSON: {"tool": {"table", "operation", "lookup", "fields", "set"}}')
    c.add_argument("--script", action="append", default=[], metavar="NAME=FILE", help="a missing script include")
    c.add_argument("--json", action="store_true", help="print the whole report as JSON")
    c.add_argument("--out", type=Path, help="folder for tools.json, gate.json and data-policies.json")
    g = commands.add_parser("gate", help="serve the tools over MCP on this machine, with the gate in front")
    g.add_argument("--update-set", required=True, type=Path)
    g.add_argument("--tools", required=True, type=Path, help="tools.json written by check --out")
    g.add_argument("--gate", required=True, type=Path, help="gate.json written by check --out")
    g.add_argument("--instance", required=True, help="https address of a development instance")
    g.add_argument("--account-id", default=None, help="sys_id of the account the agent uses")
    g.add_argument("--script", action="append", default=[], metavar="NAME=FILE")
    g.add_argument("--port", type=int, default=8765)
    a = commands.add_parser("approvals", help="list, approve or decline what waits at a running gate")
    a.add_argument("id", nargs="?")
    a.add_argument("--decline", action="store_true")
    a.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    try:
        return {"check": run_check, "gate": run_gate, "approvals": run_approvals}[args.command](args)
    except (ExportError, ToolError, OSError, ValueError) as e:
        print(f"preflight: {e}", file=sys.stderr)
        return 2


def _scripts(given: list[str]) -> dict:
    if any("=" not in g for g in given):
        raise ValueError("--script needs NAME=FILE")
    return {name: Path(file).read_text() for name, file in (g.split("=", 1) for g in given)}


def run_check(args) -> int:
    bindings = json.loads(args.bindings.read_text()) if args.bindings else None
    roles = [r.strip() for r in args.account_roles.split(",") if r.strip()]
    report = check(args.update_set.read_bytes(), args.tools.read_bytes(), roles, _scripts(args.script), bindings)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for name, content in (("tools", report["files"]["tools"]), ("gate", report["files"]["gate"]),
                              ("data-policies", report["files"]["data_policies"])):
            (args.out / f"{name}.json").write_text(json.dumps(content, indent=2) + "\n")
    print(json.dumps(report, indent=2) if args.json else as_text(report))
    failed = [(why, t["name"]) for why in args.fail_on for t in report["tools"] if FAIL[why](t)]
    for why, tool in failed:
        print(f"preflight: {tool} fails on {why}", file=sys.stderr)
    return 1 if failed else 0


def as_text(report: dict) -> str:
    lines = [report["headline"], ""]
    lost = [(t["name"], u) for t in report["tools"] for u in t["unread"]]
    lines.append("Could not read")
    lines += [f"  {name}: {u['what']}, {u['why']}" + (f" ({u['rule']}, line {u['line']})" if u["line"] else "")
              for name, u in lost] or ["  nothing"]
    lines += [f"  export: {u['what']}, {u['why']}" for u in report["unread"]]
    for t in report["tools"]:
        lines += ["", f"{t['name']}: {t['verdict']}. {t['why']}"]
        lines += [f"  skips: {s['label']} is {s['form']} on the form ({s['rule']}). {s['agent']}" + "".join(
            f". {n}" for n in s["notes"]) for s in t["skipped"]]
        for e in t["effects"]:
            place = f" [{e['script'] or e['rule']}, line {e['line']}]" if e["line"] else ""
            lines.append(("  " if e["kind"] == "abort" else "  sets off: ") + e["words"] + place)
    if report["access"]:
        lines += ["", "Open to the account, needed by no tool"]
        lines += [f"  {a['operation']} {a['table']}{'.' + a['field'] if a['field'] else ''} (through "
                  f"{', '.join(a['through'])})" for a in report["access"]]
    m = report["measured"]
    return "\n".join([*lines, "", f"{m['records']} records, {m['understood']} of {m['scripts']} scripts fully "
                                  f"understood, {m['ms']} ms"])


def instance_from(address: str):
    from .instance import Instance

    url = urlsplit(address)
    if url.scheme != "https" and url.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("The instance address must start with https://")
    token, user = os.environ.get("INSTANCE_TOKEN", ""), os.environ.get("INSTANCE_USER", "")
    if not token and not user:
        raise ValueError("Set INSTANCE_TOKEN, or INSTANCE_USER and INSTANCE_PASSWORD")
    basic = None if token else (user, os.environ.get("INSTANCE_PASSWORD", ""))
    return Instance(address.rstrip("/"), token=token, basic=basic)


def build_gate(args, instance):
    from .gate import Gate
    from .rules import load
    from .tools import read_tools

    export, config = args.update_set.read_bytes(), json.loads(args.gate.read_text())
    if config.get("made_from_sha256") != hashlib.sha256(export).hexdigest():
        raise ValueError("The gate file was made from another export. Run preflight check --out again")
    book = load(export, _scripts(args.script))
    tools = read_tools(args.tools.read_bytes(), book, config["tools"])
    return Gate(book, tools, config["tools"], instance, args.account_id)


def gate_app(gate, key: str, port: int):
    """/mcp for the agent, /approvals for a person who holds the key. The agent's side never sees the key."""
    from mcp.server.transport_security import TransportSecuritySettings
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    from .gate import ApprovalError
    from .mcp_server import McpEndpoint, build_server

    def allowed(request) -> bool:
        return secrets.compare_digest(request.headers.get("x-approver-key", "").encode(), key.encode())

    def listed(request):
        if not allowed(request):
            return JSONResponse({"error": "wrong approver key"}, 403)
        return JSONResponse([a.public() for a in gate.approvals.values() if a.status == "waiting"])

    def decided(request):
        if not allowed(request):
            return JSONResponse({"error": "wrong approver key"}, 403)
        try:
            done = gate.decide(request.path_params["id"], request.path_params["what"] == "approve")
            return JSONResponse(done.public())
        except ApprovalError as e:
            return JSONResponse({"error": str(e)}, 409)

    hosts = TransportSecuritySettings(allowed_hosts=[f"127.0.0.1:{port}", f"localhost:{port}"])
    server = McpEndpoint(build_server("agent-write-preflight", lambda _request: (
        lambda: [t.raw for t in gate.connected()], gate.call)), hosts)
    return Starlette(routes=[Route("/mcp", server), Route("/approvals", listed),
                             Route("/approvals/{id}/{what:str}", decided, methods=["POST"])],
                     lifespan=lambda _app: server.run())


def run_gate(args) -> int:
    import uvicorn

    gate = build_gate(args, instance_from(args.instance))
    key = os.environ.get("APPROVER_KEY") or secrets.token_urlsafe(12)
    print(f"MCP address for the agent: http://127.0.0.1:{args.port}/mcp\n"
          f"Connected tools: {', '.join(t.name for t in gate.connected()) or 'none'}\n"
          f"To approve, in another terminal: APPROVER_KEY={key} preflight approvals --port {args.port}", flush=True)
    uvicorn.run(gate_app(gate, key, args.port), host="127.0.0.1", port=args.port, log_level="warning")
    return 0


def run_approvals(args) -> int:
    base, headers = f"http://127.0.0.1:{args.port}/approvals", {"x-approver-key": os.environ.get("APPROVER_KEY", "")}
    try:
        with httpx.Client(headers=headers, trust_env=False) as http:
            r = http.post(f"{base}/{args.id}/{'decline' if args.decline else 'approve'}") if args.id else http.get(base)
    except httpx.HTTPError as e:
        raise ValueError(f"No gate answers on port {args.port}") from e
    body = r.json()
    if r.status_code != 200:
        print(f"preflight: {body['error']}", file=sys.stderr)
        return 1
    for a in [body] if args.id else body:
        print(f"{a['id']}  {a['status']}  {a['tool']} {json.dumps(a['arguments'])}\n  {a['summary']}")
    if not args.id and not body:
        print("Nothing waits")
    return 0


if __name__ == "__main__":
    sys.exit(main())
