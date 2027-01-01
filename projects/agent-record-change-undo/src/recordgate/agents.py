"""The MCP server the two agents work through, and the playback of their recorded wishes.

The server has read tools and one tool that adds a waiting change. No tool changes a record.
"""

import json
import logging
from typing import Any

from mcp import Client
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from .store import AGENTS, DATA, FIELDS, SEED, VALUES, Refused, Visitor

logging.getLogger("mcp").setLevel(logging.CRITICAL)
READ = ToolAnnotations(read_only_hint=True)


def _check(visitor: Visitor, agent: str, company, field, before, after, why, source, rests_on) -> list:
    """Code checks what the model says before a person sees it."""
    def company_ok(name):
        if name not in visitor.records:
            raise ToolError("Unknown company.")

    def value_ok(name, value):
        if name not in FIELDS or value not in VALUES[name]:
            raise ToolError("Unknown field or value.")

    company_ok(company)
    value_ok(field, before)
    value_ok(field, after)
    if before == after:
        raise ToolError("The change changes nothing.")
    if source not in SEED["agent_sources"][agent]:
        raise ToolError("Unknown source for this agent.")
    if not 0 < len(why) <= 200:
        raise ToolError("Say why in 1 to 200 characters.")
    facts = []
    for fact in rests_on[:6]:
        company_ok(fact.get("company"))
        if fact.get("kind") == "customer" and isinstance(fact.get("is"), bool):
            facts.append({"kind": "customer", "company": fact["company"], "is": fact["is"]})
        elif fact.get("kind") == "field":
            value_ok(fact.get("field"), fact.get("value"))
            facts.append({k: fact[k] for k in ("kind", "company", "field", "value")})
        else:
            raise ToolError("Unknown kind of fact.")
    return facts


def build_server(visitor: Visitor, agent: str) -> MCPServer:
    """One server per agent, so that an agent cannot sign as the other one."""
    server = MCPServer(f"records-for-{agent}", log_level="CRITICAL")

    @server.tool(annotations=READ)
    def list_companies() -> dict[str, Any]:
        """Names of all companies."""
        return {"companies": list(visitor.records)}

    @server.tool(annotations=READ)
    def read_company(company: str) -> dict[str, Any]:
        """One company's record as it is now."""
        with visitor.lock:
            if company not in visitor.records:
                raise ToolError("Unknown company.")
            return {"company": company, **visitor.records[company], "last_paid": visitor.paid[company],
                    "customer": visitor.is_customer(company)}

    @server.tool(annotations=READ)
    def customer_definition() -> dict[str, Any]:
        """The shared meaning of "customer"."""
        return {**visitor.definition, "means": visitor.meaning()}

    @server.tool(annotations=READ)
    def count_customers() -> dict[str, Any]:
        """How many companies are customers by the shared meaning."""
        with visitor.lock:
            return {"customers": visitor.customer_count(), "companies": len(visitor.records),
                    "paid_within_months": visitor.months()}

    @server.tool(annotations=READ)
    def payments_status() -> dict[str, Any]:
        """When payments last came in."""
        ran = SEED["import_runs_at"] if visitor.imported else SEED["payments_last_ran"]
        return {"last_ran": ran, "missed_nights": visitor.missed_nights()}

    @server.tool(annotations=READ)
    def waiting_changes() -> dict[str, Any]:
        """Changes that no person has decided yet."""
        with visitor.lock:
            return {"waiting": [p.title() for p in visitor.proposals if p.status == "waiting"]}

    @server.tool(annotations=READ)
    def my_decisions() -> dict[str, Any]:
        """What people decided on this agent's changes, and why."""
        return {"decisions": visitor.decisions(agent)}

    @server.tool()
    def propose_change(company: str, field: str, before: str, after: str, why: str, source: str,
                       rests_on: list[dict]) -> dict[str, Any]:
        """Ask a person to change one field of one record. Nothing changes until they say yes."""
        facts = _check(visitor, agent, company, field, before, after, why, source, rests_on)
        try:
            visitor.propose(agent, company, field, before, after, why, source, facts)
        except Refused as stop:
            raise ToolError(str(stop)) from stop
        return {"waiting_for_a_person": True}

    return server


def recorded_wishes(agent: str) -> list:
    return json.loads((DATA / f"answer-{agent}.json").read_text())["changes"]


async def new_visitor() -> Visitor:
    visitor = Visitor()
    for agent in AGENTS:
        async with Client(build_server(visitor, agent)) as client:
            for wish in recorded_wishes(agent):
                result = await client.call_tool("propose_change", wish)
                if result.is_error:
                    logging.getLogger(__name__).warning("recorded wish rejected: %s", result.content)
    return visitor


async def ask_both(visitor: Visitor, company: str | None) -> dict[str, Any]:
    """What each agent reads right now, through its own tools."""
    seen = {}
    for agent in AGENTS:
        async with Client(build_server(visitor, agent)) as client:
            count = (await client.call_tool("count_customers", {})).structured_content
            record = None
            if company:
                record = (await client.call_tool("read_company", {"company": company})).structured_content
            told = (await client.call_tool("my_decisions", {})).structured_content["decisions"]
        seen[agent] = {"count": count, "record": record, "told": told[-1] if told else None}
    return seen
