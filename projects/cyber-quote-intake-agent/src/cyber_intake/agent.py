"""The workflow: read, look up, scan, check, price, stage. Every tool call goes over MCP."""

import asyncio
import contextlib
import json
import time

from mcp.shared.memory import create_connected_server_and_client_session

from cyber_intake import extract, rules
from cyber_intake.cases import CASES
from cyber_intake.server import PERMISSIONS, build_server
from cyber_intake.store import Store

RETRIES = 2


class ToolFailed(Exception):
    pass


async def _call(session, trace: list, name: str, args: dict, retries: int = 0) -> dict:
    for attempt in range(1, retries + 2):
        started = time.perf_counter()
        result = await session.call_tool(name, args)
        text = result.content[0].text if result.content else ""
        step = {"tool": name, "permission": PERMISSIONS[name], "args": args,
                "ok": not result.isError, "attempt": attempt,
                "ms": round((time.perf_counter() - started) * 1000, 1)}
        trace.append(step)
        if not result.isError:
            step["result"] = json.loads(text)
            return step["result"]
        step["error"] = text
    raise ToolFailed(f"{name} failed {retries + 1} times")


async def run_case(store: Store, case_id: str, email: str | None = None,
                   use_model: bool = False, visitor: str = "",
                   cross_check: bool = True) -> dict:
    case = CASES[case_id]
    email = email or case["email"]
    domain = case["domain"]
    reading = await asyncio.to_thread(extract.read, email, use_model, visitor)
    claims = reading["claims"]
    out = {"case": case_id, "reading": reading, "trace": [], "stops": [], "quote": None,
           "change_id": None}
    server = build_server(store)
    async with create_connected_server_and_client_session(server._mcp_server) as session:
        try:
            account = await _call(session, out["trace"], "lookup_account", {"domain": domain})
            scan = await _call(session, out["trace"], "scan_domain", {"domain": domain},
                               retries=RETRIES)
        except ToolFailed as exc:
            out["outcome"] = "stopped"
            out["stops"] = [{"code": "tool_down",
                             "text": f"{exc}. Nothing was staged or written."}]
            store.log("agent", "stopped", f"{domain}: {exc}")
            return out
        out["scan"] = scan
        for key in reading["disagreements"]:
            out["stops"].append({"code": "readers_disagree",
                                 "text": f"Model and pattern reader disagree on {key}"})
        out["stops"] += rules.reasons_to_stop(claims, scan, cross_check)
        if out["stops"]:
            out["outcome"] = "needs_person"
            store.log("agent", "asked_person",
                      f"{domain}: " + ", ".join(s["code"] for s in out["stops"]))
            return out
        await _price_and_stage(session, out, domain, claims, account["prior_claims"])
    out["outcome"] = "awaiting_approval"
    return out


async def _price_and_stage(session, out, domain, claims, prior_claims) -> None:
    out["quote"] = await _call(session, out["trace"], "price_quote", {
        "revenue_usd": claims["revenue_usd"], "limit_usd": claims["limit_usd"],
        "mfa": claims["mfa"], "backups": claims["backups"], "edr": claims["edr"],
        "prior_claims": prior_claims})
    staged = await _call(session, out["trace"], "stage_quote", {
        "domain": domain, "premium_usd": out["quote"]["premium_usd"],
        "limit_usd": claims["limit_usd"]})
    out["change_id"] = staged["change_id"]


async def resolve(store: Store, run: dict, revenue_usd: int | None = None) -> dict:
    """A person answers the agent's question: trust the scan, supply missing facts, and
    sign for the limit. Unverified controls are priced as absent."""
    domain = CASES[run["case"]]["domain"]
    claims = dict(run["reading"]["claims"])
    scan = run["scan"]
    claims["revenue_usd"] = revenue_usd or claims["revenue_usd"]
    if not claims["revenue_usd"] or not claims["limit_usd"]:
        raise ValueError("revenue and limit are required to price")
    claims["mfa"] = bool(scan["mfa_remote"]) and not scan["open_rdp"]
    claims["backups"] = bool(scan["offline_backups"])
    claims["edr"] = bool(scan["edr"])
    store.log("underwriter", "answered", f"{domain}: price on scan findings")
    server = build_server(store)
    async with create_connected_server_and_client_session(server._mcp_server) as session:
        account = await _call(session, run["trace"], "lookup_account", {"domain": domain})
        await _price_and_stage(session, run, domain, claims, account["prior_claims"])
    run["outcome"] = "awaiting_approval"
    return run


async def human_write(store: Store, change_id: str, action: str) -> dict:
    """Runs only from the approval buttons: mint a token, then call the gated tool."""
    token = store.mint(change_id, action)
    tool = f"{action}_quote"
    trace: list = []
    server = build_server(store)
    async with create_connected_server_and_client_session(server._mcp_server) as session:
        try:
            await _call(session, trace, tool, {"change_id": change_id,
                                               "approval_token": token})
        except ToolFailed:
            store.tokens.pop(token, None)
    trace[0]["args"]["approval_token"] = "(single use)"
    return trace[0]


async def agent_tries_to_commit(store: Store, change_id: str) -> dict:
    trace: list = []
    server = build_server(store)
    async with create_connected_server_and_client_session(server._mcp_server) as session:
        with contextlib.suppress(ToolFailed):
            await _call(session, trace, "commit_quote", {"change_id": change_id})
    return trace[0]
