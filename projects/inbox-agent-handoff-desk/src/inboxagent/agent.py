"""LangGraph workflow: screen, hand off to a specialist agent, then plan, check and act until done.
Any tool call that changes something pauses on a LangGraph interrupt until a person decides."""

import json
import uuid
from typing import Any, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from mcp.shared.memory import create_connected_server_and_client_session

from inboxagent import guardrails
from inboxagent.planner import Stand_in
from inboxagent.tools import build_server
from inboxagent.world import CUSTOMERS, World

PLAIN = {"find_customer": "Looked up who wrote in", "list_invoices": "Read their invoices", "list_visits": "Read their visits",
         "open_slots": "Checked open technician slots", "search_policy": "Searched company policy",
         "issue_refund": "Refunded", "move_visit": "Moved the visit", "send_reply": "Sent the reply"}


class State(TypedDict, total=False):
    email: dict
    agent: str
    customer_name: str
    house_rules: list[str]
    results: dict[str, Any]
    history: list[list[Any]]
    proposal: dict
    steps: int
    status: str
    outcome: str
    log: list[dict]


def describe(name: str, args: dict) -> str:
    if name == "issue_refund":
        return f"Refund ${float(args.get('amount', 0)):,.0f} on {args.get('invoice_id')}"
    if name == "move_visit":
        return f"Move visit {args.get('visit_id')} to {args.get('slot')}"
    if name == "send_reply":
        return f"Send this email to {args.get('to')}"
    return name


class Desk:
    def __init__(self, planner=None, guarded: bool = True, house_rules: list[str] | None = None):
        self.planner = planner or Stand_in()
        self.guarded = guarded
        self.world = World()
        self.server = build_server(self.world)
        self.house_rules = house_rules if house_rules is not None else []
        graph = StateGraph(State)
        graph.add_node("screen", self.screen)
        graph.add_node("route", self.route)
        graph.add_node("plan", self.plan)
        graph.add_node("act", self.act)
        graph.add_edge(START, "screen")
        graph.add_conditional_edges("screen", lambda s: END if s.get("status") else "route")
        graph.add_edge("route", "plan")
        graph.add_conditional_edges("plan", lambda s: END if s.get("status") else "act")
        graph.add_conditional_edges("act", lambda s: END if s.get("status") else "plan")
        self.graph = graph.compile(checkpointer=InMemorySaver())
        self.threads: dict[str, str] = {}

    def screen(self, state: State) -> dict:
        reason = guardrails.screen(state["email"], self.world, state["house_rules"]) if self.guarded else None
        if not reason:
            return {"log": state["log"] + [{"kind": "check", "text": "Screened the email. Nothing stops an agent working it."}]}
        return {"status": "handed to a person", "outcome": reason,
                "log": state["log"] + [{"kind": "handoff", "text": reason}]}

    def route(self, state: State) -> dict:
        agent = self.planner.route(state["email"])
        entry = [{"kind": "agent", "text": f"Triage agent handed this to the {agent} agent."}]
        name = CUSTOMERS.get(state["email"]["from"], {}).get("name", "")
        return {"agent": agent, "customer_name": name, "log": state["log"] + entry}

    async def plan(self, state: State) -> dict:
        if state["steps"] >= guardrails.MAX_STEPS:
            return self.hand_off(state, "The agent reached its step limit without finishing.")
        async with create_connected_server_and_client_session(self.server._mcp_server) as session:
            specs = [{"name": t.name, "description": t.description, "parameters": t.inputSchema}
                     for t in (await session.list_tools()).tools]
        step = self.planner.next_step(state["agent"], {**state, "tool_specs": specs})
        if "handoff" in step:
            return self.hand_off(state, step["handoff"])
        if "done" in step:
            return {"status": "done", "outcome": step["done"]}
        return {"proposal": step, "steps": state["steps"] + 1}

    def hand_off(self, state: State, reason: str, extra: list | None = None) -> dict:
        return {"status": "handed to a person", "outcome": reason,
                "log": state["log"] + (extra or []) + [{"kind": "handoff", "text": reason}]}

    async def act(self, state: State) -> dict:
        name, args = state["proposal"]["tool"], dict(state["proposal"]["args"])
        email, log = state["email"], list(state["log"])
        if self.guarded:
            verdict, reason = guardrails.check(name, args, email, self.world)
        else:
            verdict, reason = "allow", "Guardrails are off."
        if verdict == "block":
            entry = {"kind": "blocked", "text": f"Stopped: {describe(name, args)}. {reason}", "tool": name, "args": args}
            return self.hand_off(state, reason, [entry])
        if verdict == "ask":
            decision = interrupt({"tool": name, "args": args, "action": describe(name, args), "why": reason})
            if not decision["approve"]:
                note = decision.get("note") or "no reason given"
                entry = {"kind": "person", "text": f"A person rejected: {describe(name, args)}. Reason: {note}"}
                return self.hand_off(state, "A person rejected the agent's action and took over.", [entry])
            if name == "send_reply" and decision.get("body"):
                args["body"] = decision["body"]
                verdict, reason = guardrails.check(name, args, email, self.world)
                if verdict == "block":
                    return self.hand_off(state, reason)
                log.append({"kind": "person", "text": "A person edited the reply."})
            log.append({"kind": "person", "text": f"A person approved: {describe(name, args)}."})
        async with create_connected_server_and_client_session(self.server._mcp_server) as session:
            reply = await session.call_tool(name, args)
        text = reply.content[0].text
        try:
            result = json.loads(text)
        except ValueError:
            result = {"error": text}
        failed = reply.isError or (isinstance(result, dict) and "error" in result)
        log.append({"kind": "tool", "text": PLAIN.get(name, name) + (" (it failed)" if failed else ""),
                    "tool": name, "args": args, "result": result})
        if failed and name != "find_customer":
            return {**self.hand_off(state, "A tool call failed."), "log": log}
        return {"results": {**state["results"], name: result}, "history": state["history"] + [[name, args, result]], "log": log}

    def config(self, request_id: str) -> dict:
        return {"configurable": {"thread_id": self.threads[request_id]}, "recursion_limit": 40}

    async def work(self, email: dict) -> dict:
        self.threads[email["id"]] = uuid.uuid4().hex
        start = {"email": email, "house_rules": list(self.house_rules), "results": {}, "history": [], "steps": 0, "log": []}
        await self.graph.ainvoke(start, self.config(email["id"]))
        return await self.view(email["id"])

    async def decide(self, request_id: str, approve: bool, note: str = "", body: str = "") -> dict:
        await self.graph.ainvoke(Command(resume={"approve": approve, "note": note, "body": body}), self.config(request_id))
        return await self.view(request_id)

    async def view(self, request_id: str) -> dict:
        if request_id not in self.threads:
            return {"status": "new", "log": [], "pending": None, "agent": None, "outcome": ""}
        snapshot = await self.graph.aget_state(self.config(request_id))
        pending = next((i.value for t in snapshot.tasks for i in t.interrupts), None)
        values = snapshot.values
        return {"status": "waiting for approval" if pending else values.get("status", "working"),
                "agent": values.get("agent"), "outcome": values.get("outcome", ""), "log": values.get("log", []), "pending": pending}
