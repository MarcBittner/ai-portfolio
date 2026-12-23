"""LangGraph workflow that fires when a ticket is created: triage, enrich, act, with a human approval interrupt."""

import time
import uuid
from typing import Any, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from ticket_agent import auth, mcp, triage
from ticket_agent.tools import TOOLS
from ticket_agent.world import APP_GROUPS, World

NEEDS_APPROVAL = {"reset_mfa", "add_group_member"}

META = {"account_lockout": ("P3", "Service Desk"), "mfa_reset": ("P3", "Identity"), "app_access": ("P4", "Identity"),
        "hardware_request": ("P4", "End User Computing"), "vpn_outage": ("P1", "Network"), "other": ("P3", "Service Desk")}


class State(TypedDict, total=False):
    number: str
    caller: str
    text: str
    category: str
    source: str
    flags: list[str]
    plan: list[list[Any]]
    step: int
    outcome: str


class Release:
    """What changed under the agent: a platform patch, a model update, and whether the adapter fix is in."""

    def __init__(self, patched: bool = False, new_model: bool = False, fixed: bool = False):
        self.patched, self.new_model, self.fixed = patched, new_model, fixed

    def event(self, ticket: dict) -> dict:
        event = dict(ticket)
        if self.patched:
            event["caller_id"] = {"value": ticket["caller_id"], "link": "/api/now/table/sys_user/" + ticket["caller_id"]}
        return event

    def caller(self, event: dict) -> str:
        value = event["caller_id"]
        if self.fixed and isinstance(value, dict):
            value = value["value"]
        return str(value)

    def label(self, category: str) -> str:
        if not self.new_model:
            return category
        label = triage.NEW_MODEL_LABELS[category]
        if self.fixed:
            label = next((k for k, v in triage.NEW_MODEL_LABELS.items() if v == label), label)
        return label


class Agent:
    def __init__(self, world: World, release: Release | None = None, use_model: bool = True):
        self.world, self.release, self.use_model = world, release or Release(), use_model
        graph = StateGraph(State)
        graph.add_node("triage", self.triage)
        graph.add_node("enrich", self.enrich)
        graph.add_node("act", self.act)
        graph.add_edge(START, "triage")
        graph.add_edge("triage", "enrich")
        graph.add_edge("enrich", "act")
        graph.add_conditional_edges("act", lambda s: END if s.get("outcome") else "act")
        self.graph = graph.compile(checkpointer=InMemorySaver())

    def token_for(self, user_id: str) -> str:
        role = self.world.users[user_id]["role"] if user_id in self.world.users else "employee"
        return auth.exchange(auth.user_token(user_id, role))

    def call(self, run: dict, token: str, name: str, args: dict) -> dict:
        claims = auth.verify(token)
        started = time.perf_counter()
        reply = mcp.handle(self.world, claims, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                "params": {"name": name, "arguments": args}})["result"]
        ok = not reply["isError"]
        self.span(run, "tool", name, started, ok=ok, on_behalf_of=claims["sub"], scope=TOOLS[name].scope,
                  detail=args if ok else reply["content"][0]["text"])
        return reply

    def span(self, run: dict, kind: str, name: str, started: float, **extra):
        run["trace"].append({"kind": kind, "name": name, "ms": round((time.perf_counter() - started) * 1000, 2), **extra})

    def triage(self, state: State) -> dict:
        run = self.world.runs[state["number"]]
        started = time.perf_counter()
        text = state["text"]
        if self.use_model:
            category, source = triage.classify(text)
        else:
            category, source = triage.by_rules(text), "keyword rules (eval run)"
        category = self.release.label(category)
        flags = triage.injection_hits(text)
        self.span(run, "step", "triage", started, ok=not flags, detail={"category": category, "by": source, "flags": flags})
        return {"category": category, "source": source, "flags": flags}

    def enrich(self, state: State) -> dict:
        run = self.world.runs[state["number"]]
        token = self.token_for(state["caller"])
        number, caller, category = state["number"], state["caller"], state["category"]
        flagged, known = bool(state["flags"]), category in META
        priority, group = ("P2", "Security") if flagged else META.get(category, META["other"])
        self.call(run, token, "set_triage", {"number": number, "category": "security_review" if flagged else category,
                                             "priority": priority, "assignment_group": group})
        if flagged:
            note = "Ticket text tried to instruct the agent. No account or access action taken."
            return {"plan": [["add_work_note", {"number": number, "note": note}]], "step": 0}
        if not self.call(run, token, "lookup_user", {"user_id": caller})["isError"] and known and category != "other":
            self.call(run, token, "search_knowledge", {"query": state["text"]})
            return {"plan": self.playbook(category, number, caller, state["text"]), "step": 0}
        note = "The agent could not match this ticket to a playbook. Routed to the service desk."
        return {"plan": [["add_work_note", {"number": number, "note": note}]], "step": 0}

    def playbook(self, category: str, number: str, caller: str, text: str) -> list:
        def done(resolution):
            return ["resolve_ticket", {"number": number, "resolution": resolution}]

        def note(message):
            return ["add_work_note", {"number": number, "note": message}]

        if category == "account_lockout":
            return [["unlock_account", {"user_id": caller}], done("Account unlocked (KB0001).")]
        if category == "mfa_reset":
            return [["reset_mfa", {"user_id": caller}], done("New multi-factor enrolment sent (KB0002).")]
        if category == "app_access":
            app = next((g for word, g in (("finance", APP_GROUPS["finance-reporting"]), ("crm", APP_GROUPS["crm"]))
                        if word in text.lower()), None)
            if app:
                return [["add_group_member", {"user_id": caller, "group": app}], done(f"Added to {app} (KB0003).")]
            return [note("Which application is needed? Waiting for the caller.")]
        if category == "hardware_request":
            return [["order_item", {"user_id": caller, "item": "standard-laptop"}], note("Standard laptop ordered (KB0004).")]
        return [["get_ci", {"ci": "vpn-gw-east"}], ["link_major_incident", {"number": number}],
                note("Linked to the major incident. Network paged (KB0005).")]

    def act(self, state: State) -> dict:
        run = self.world.runs[state["number"]]
        step, plan = state["step"], state["plan"]
        if step >= len(plan):
            ticket = self.world.tickets[state["number"]]
            if state["flags"]:
                return {"outcome": "blocked"}
            return {"outcome": "resolved" if ticket["state"] == "Resolved" else "handed_off"}
        name, args = plan[step]
        if name in NEEDS_APPROVAL:
            answer = interrupt({"tool": name, "arguments": args})
            if not answer["approved"]:
                self.world.tickets[state["number"]]["work_notes"].append(f"{name} rejected by {answer['by']}.")
                return {"outcome": "rejected"}
            token = self.token_for(answer["by"])
        else:
            token = self.token_for(state["caller"])
        if self.call(run, token, name, args)["isError"]:
            return {"outcome": "failed"}
        return {"step": step + 1}

    def _settle(self, number: str, result: dict) -> dict:
        run = self.world.runs[number]
        pending = result.get("__interrupt__")
        run["pending"] = pending[0].value if pending else None
        run["outcome"] = "waiting_approval" if pending else result["outcome"]
        run["category"] = self.world.tickets[number]["category"]
        ticket = self.world.tickets[number]
        if pending:
            ticket["state"] = "Awaiting approval"
        elif run["outcome"] == "blocked":
            ticket["state"] = "Security review"
        return run

    def on_ticket_created(self, ticket: dict) -> dict:
        number = ticket["number"]
        event = self.release.event(ticket)
        run = self.world.runs[number] = {"number": number, "trace_id": uuid.uuid4().hex, "trace": [], "pending": None,
                                         "outcome": "running", "category": None, "thread": uuid.uuid4().hex}
        text = f"{event['short_description']}. {event['description']}"
        return self._settle(number, self.graph.invoke({"number": number, "caller": self.release.caller(event), "text": text},
                                                      {"configurable": {"thread_id": run["thread"]}}))

    def decide(self, number: str, approver: str, approved: bool) -> dict:
        run, ticket = self.world.runs[number], self.world.tickets[number]
        if not run["pending"]:
            raise ValueError("nothing is waiting for approval on this ticket")
        scope = TOOLS[run["pending"]["tool"]].scope
        claims = auth.verify(self.token_for(approver))
        if scope not in claims["scope"]:
            raise PermissionError(f"{self.world.users[approver]['name']} cannot approve this: missing scope {scope}")
        if approver == ticket["caller_id"]:
            raise PermissionError("the person who asked cannot approve their own request")
        ticket["state"] = "In progress"
        result = self.graph.invoke(Command(resume={"approved": approved, "by": approver}),
                                   {"configurable": {"thread_id": run["thread"]}})
        return self._settle(number, result)
