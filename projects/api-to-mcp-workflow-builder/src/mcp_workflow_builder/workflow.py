"""Workflow model: validation against the MCP tool schemas, then execution through an MCP client."""
from __future__ import annotations

import json
import re
from typing import Any

import jsonschema
from mcp.shared.memory import create_connected_server_and_client_session

from .backend import Backend
from .data import ACCOUNTS
from .server import build_server

REF = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")
OPS = {">": lambda a, b: a > b, ">=": lambda a, b: a >= b, "==": lambda a, b: a == b,
       "!=": lambda a, b: a != b}


def _refs(value: Any) -> list[str]:
    if isinstance(value, str):
        return REF.findall(value)
    if isinstance(value, dict):
        return [r for v in value.values() for r in _refs(v)]
    return []


def validate(wf: dict[str, Any], tools: list[dict[str, Any]], events: dict[str, dict]) -> list[str]:
    """Every problem found; an empty list means the workflow can run."""
    by_name = {t["name"]: t for t in tools}
    errs: list[str] = []
    trig = wf.get("trigger")
    if not isinstance(trig, dict) or trig.get("event") not in events:
        errs.append(f"trigger event {trig.get('event') if isinstance(trig, dict) else trig!r} "
                    f"is not one of {sorted(events)}")
    steps = wf.get("steps")
    if not isinstance(steps, list) or not steps:
        return errs + ["workflow has no steps"]
    seen: list[str] = []
    for i, s in enumerate(steps):
        sid = s.get("id", f"s{i + 1}") if isinstance(s, dict) else "?"
        if not isinstance(s, dict) or s.get("tool") not in by_name:
            errs.append(f"{sid}: unknown tool {s.get('tool') if isinstance(s, dict) else s!r}")
            seen.append(sid)
            continue
        tool = by_name[s["tool"]]
        args = s.get("args", {})
        props = tool["inputSchema"]["properties"]
        for k in args:
            if k not in props:
                errs.append(f"{sid}: {s['tool']} has no argument {k!r}")
        for k in tool["inputSchema"]["required"]:
            if k not in args:
                errs.append(f"{sid}: {s['tool']} needs argument {k!r}")
        for ref in _refs(args) + ([s["when"]["ref"]] if s.get("when") else []):
            head = ref.split(".")
            if head[0] == "event":
                if len(head) < 2 or (trig and head[1] not in events.get(trig.get("event"), {})):
                    errs.append(f"{sid}: {{{{{ref}}}}} is not in the {trig.get('event') if trig else '?'} payload")
            elif head[0] == "steps":
                if len(head) < 3 or head[1] not in seen:
                    errs.append(f"{sid}: {{{{{ref}}}}} refers to a step that has not run yet")
            else:
                errs.append(f"{sid}: reference {{{{{ref}}}}} must start with event. or steps.")
        for k, v in args.items():
            if k in props and "enum" in props[k] and isinstance(v, str) and "{{" not in v \
                    and v not in props[k]["enum"]:
                errs.append(f"{sid}: {k}={v!r} is not one of {props[k]['enum']}")
        seen.append(sid)
    if len(set(seen)) != len(seen):
        errs.append("step ids are not unique")
    return errs


def _lookup(ref: str, ctx: dict[str, Any]) -> Any:
    cur: Any = ctx
    for part in ref.split("."):
        cur = cur[part]
    return cur


def _fill(value: Any, ctx: dict[str, Any]) -> Any:
    if isinstance(value, str):
        m = REF.fullmatch(value.strip())
        if m:
            return _lookup(m.group(1), ctx)
        return REF.sub(lambda m: str(_lookup(m.group(1), ctx)), value)
    if isinstance(value, dict):
        return {k: _fill(v, ctx) for k, v in value.items()}
    return value


def _holds(cond: dict[str, Any] | None, ctx: dict[str, Any]) -> bool:
    return True if not cond else OPS[cond["op"]](_lookup(cond["ref"], ctx), cond["value"])


async def run(wf: dict[str, Any], event: dict[str, Any], *, account: str = "acct_a",
              dry_run: bool = True, backend: Backend | None = None) -> dict[str, Any]:
    """Execute through a real MCP client session; writes are simulated when dry_run."""
    backend = backend or Backend()
    ctx: dict[str, Any] = {"event": event["data"], "steps": {}}
    trace: list[dict[str, Any]] = []
    if not _holds(wf.get("when"), ctx):
        return {"fired": False, "trace": [], "reason": "trigger condition not met"}
    async with create_connected_server_and_client_session(
            build_server(backend, account, dry_run=dry_run)) as session:
        for s in wf["steps"]:
            if not _holds(s.get("when"), ctx):
                trace.append({"step": s["id"], "tool": s["tool"], "status": "skipped",
                              "detail": f"condition {s['when']['ref']} {s['when']['op']} {s['when']['value']} was false"})
                continue
            args = _fill(s.get("args", {}), ctx)
            res = await session.call_tool(s["tool"], args)
            text = res.content[0].text if res.content else ""
            if res.isError:
                trace.append({"step": s["id"], "tool": s["tool"], "args": args,
                              "status": "error", "detail": text})
                break
            out = json.loads(text)
            ctx["steps"][s["id"]] = out
            trace.append({"step": s["id"], "tool": s["tool"], "args": args,
                          "status": "simulated" if dry_run and _is_write(s["tool"]) else "ok",
                          "result": out})
    return {"fired": True, "trace": trace, "dry_run": dry_run,
            "ok": all(t["status"] != "error" for t in trace)}


def _is_write(tool: str) -> bool:
    from .data import SPEC
    from .tools import tools_from_spec
    return next(t for t in tools_from_spec(SPEC) if t["name"] == tool)["write"]


def args_schema_ok(tool: dict[str, Any], args: dict[str, Any]) -> bool:
    try:
        jsonschema.validate(args, tool["inputSchema"])
        return True
    except jsonschema.ValidationError:
        return False


def access_test(wf: dict[str, Any], event: dict[str, Any]) -> list[dict[str, Any]]:
    import asyncio

    checks = []
    for acct, expect, why in (
            ("acct_a", "pass", "the customer's own app user"),
            ("acct_b", "refuse", "a second tenant must not see the first tenant's records"),
            ("acct_a_readonly", "refuse", "a read-only app user must not trigger writes")):
        r = asyncio.run(run(wf, event, account=acct, dry_run=False))
        err = next((t for t in r["trace"] if t["status"] == "error"), None)
        got = "refuse" if err else "pass"
        checks.append({"account": acct, "name": ACCOUNTS[acct]["name"], "why": why, "expected": expect,
                       "got": got, "ok": got == expect, "detail": err["detail"] if err else "all steps ran"})
    return checks
