"""The one gateway: every model call and every tool call of the three agents passes here."""

import secrets
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

import jwt
from jsonschema import Draft202012Validator
from mcp.shared.memory import create_connected_server_and_client_session

from . import toolserver
from .catalog import RUN_LIMIT, TOOLS, company, questions, scopes_of

# Made when the process starts and never written anywhere.
KEY = secrets.token_bytes(32)
TOKEN_SECONDS = 600
GATEWAY = "gateway.platform"
MAX_HAND_OVERS = 3
HAND_OVERS_ALLOWED = {("service_desk", "access")}
VALIDATORS = {name: Draft202012Validator(t[4]) for name, t in TOOLS.items()}


class State:
    def __init__(self):
        data = company()
        self.people = {k: dict(v) for k, v in data["people"].items()}
        self.tickets = {k: dict(v) for k, v in data["tickets"].items()}
        self.articles = data["articles"]
        self.members = {k: list(v) for k, v in data["members"].items()}
        self.changes = {k: dict(v) for k, v in data["changes"].items()}

    def person_id(self, name):
        return next((k for k, p in self.people.items() if p["name"] == name), name)


@dataclass
class Reply:
    status: str  # answered, waiting or refused
    data: dict = field(default_factory=dict)
    reason: str = ""
    results: list = field(default_factory=list)
    reused: bool = False


class Refused(Exception):
    pass


def normalise(text):
    return " ".join(text.casefold().split()).rstrip("?.! ")


def sign(claims, lifetime=TOKEN_SECONDS, age=0):
    issued = int(time.time()) - age
    return jwt.encode({**claims, "iat": issued, "exp": issued + lifetime}, KEY, algorithm="HS256")


def read(token, audience):
    try:
        return jwt.decode(token, KEY, algorithms=["HS256"], audience=audience)
    except jwt.ExpiredSignatureError:
        raise Refused("the pass has expired") from None
    except jwt.InvalidAudienceError:
        raise Refused("the pass was issued for another audience") from None


def exchange(token, actor, identity):
    """A new pass for the agent that takes over, in the token-exchange form of RFC 8693."""
    old = read(token, GATEWAY)
    if identity == "own_signin":
        name = f"agent:{actor}"
        return sign({"sub": name, "act": {"sub": name}, "aud": GATEWAY,
                     "scope": " ".join(sorted(scopes_of(actor)))})
    scope = set(old["scope"].split()) & scopes_of(actor)
    return sign({"sub": old["sub"], "act": {"sub": f"agent:{actor}", "act": old["act"]}, "aud": GATEWAY,
                 "scope": " ".join(sorted(scope))})


def decide(state, subject, tool, args):
    """May this subject make this call? Returns (reason to refuse or None, whether it is their own record)."""
    person = state.people.get(subject)
    # An agent signed in as itself has the rights of the service account that manages access.
    role, team = (person["role"], person["team"]) if person else ("it_admin", None)
    if tool in ("get_leave_days", "get_pay_band"):
        who = args["person"]
        if who == subject:
            return None, True
        if role == "payroll":
            return None, False
        if tool == "get_leave_days" and role == "lead" and state.people[who]["team"] == team:
            return None, False
        return "this person's record is not yours to open", False
    if tool == "get_ticket":
        ticket = state.tickets.get(args["ticket_id"])
        if ticket and ticket["owner"] == subject:
            return None, True
        return (None if ticket and role == "it_admin" else "no ticket of yours has this number"), False
    if tool == "get_groups":
        if args["person"] == subject:
            return None, True
        return (None if role == "it_admin" else "only IT sees another person's groups"), False
    if tool == "request_group_change":
        if args["person"] == subject:
            return None, True
        return (None if role == "it_admin" else "you can ask only for yourself"), False
    if tool == "approve_group_change":
        change = state.changes.get(args["change_id"])
        if not change or change["status"] != "waiting":
            return "no change is waiting under this number", False
        if role != "it_admin":
            return "only IT approves a change", False
        if subject in (change["requested_by"], change["person"]):
            return "a colleague who did not ask for it must approve", False
    return None, False


def visible(state, subject, tool, raw):
    """Cut a tool's result down to what the subject may read. Returns (data, whether it holds own records)."""
    person = state.people.get(subject)
    role, team = (person["role"], person["team"]) if person else ("it_admin", None)
    if tool == "search_help":
        keep = [a for a in raw["articles"] if a["audience"] == "all" or role == "it_admin"]
        return {"articles": keep}, False
    if tool == "list_team":
        rows, own = [], False
        for row in raw["rows"]:
            mine = row["id"] == subject
            own = own or mine
            shown = {"name": row["name"]}
            if mine or role == "payroll" or (role == "lead" and raw["team"] == team):
                shown["leave_days"] = row["leave_days"]
            if mine or role == "payroll":
                shown["pay_band"] = row["pay_band"]
            rows.append(shown)
        return {"team": raw["team"], "rows": rows}, own
    return {k: v for k, v in raw.items() if k != "id"}, False


class Platform:
    def __init__(self, settings):
        self.settings = settings
        self.state = State()
        self.session = None
        self.reset()

    def reset(self):
        self.state = State()
        self.answers = {}
        self.trace = []
        self.claims_seen = []
        self.model_calls = 0
        self.runs = 0
        self.age_run_token_seconds = 0

    def plan(self, text):
        """The model step for the 30 questions, whose tool calls are written down with them."""
        self.model_calls += 1
        for q in questions():
            if normalise(q["text"]) == normalise(text):
                return {"agent": q["agent"], "calls": q["calls"]}
        raise Refused("the platform does not understand this request")

    def rights(self, person):
        p = self.state.people[person]
        return (p["role"], p["team"])

    def recall(self, person, text):
        norm = normalise(text)
        if self.settings.answer_key == "question":
            keys = [("question", norm)]
        else:
            keys = [("person", person, self.rights(person), norm), ("rights", self.rights(person), norm)]
        for key in keys:
            stored = self.answers.get(key)
            if stored and time.monotonic() - stored[0] < self.settings.keep_answers_minutes * 60:
                return stored[1]
        return None

    def keep(self, person, text, reply, own):
        norm = normalise(text)
        if self.settings.answer_key == "question":
            key = ("question", norm)
        elif own:
            key = ("person", person, self.rights(person), norm)
        else:
            key = ("rights", self.rights(person), norm)
        self.answers[key] = (time.monotonic(), reply)

    def span(self, operation, agent, subject, **more):
        record = {"name": f"{operation} {more.get('gen_ai.tool.name', agent)}",
                  "gen_ai.operation.name": operation, "gen_ai.agent.name": agent,
                  "gen_ai.conversation.id": f"run-{self.runs}", **more}
        if subject in self.state.people:
            record["enduser.id"] = subject
        self.trace.append(record)

    async def ask(self, person, text, plan=None):
        self.runs += 1
        if self.settings.keep_answers_minutes:
            stored = self.recall(person, text)
            if stored:
                self.span("invoke_agent", stored.results[0]["agent"], person, reused=True)
                return Reply(stored.status, stored.data, stored.reason, stored.results, reused=True)
        try:
            plan = plan or self.plan(text)
            reply, own = await self.carry_out(person, plan)
        except Refused as refusal:
            return Reply("refused", reason=str(refusal))
        # Only answers to questions are kept: never a refusal, never something that changed a record.
        if (self.settings.keep_answers_minutes and reply.status == "answered"
                and not any(TOOLS[r["tool"]][2] for r in reply.results)):
            self.keep(person, text, reply, own)
        return reply

    async def carry_out(self, person, plan):
        agent = plan["agent"]
        claims = {"sub": person, "act": {"sub": f"agent:{agent}"}, "aud": GATEWAY,
                  "scope": " ".join(sorted(RUN_LIMIT[agent]))}
        token = sign(claims, age=self.age_run_token_seconds)
        self.claims_seen.append(claims)
        self.span("invoke_agent", agent, person)

        # "me" is filled in by the agent the person talks to, before any hand-over.
        own = False
        calls = []
        for call in plan["calls"]:
            args = dict(call["args"])
            if args.get("person") == "me":
                args["person"], own = self.state.people[person]["name"], True
            if args.get("team") == "mine":
                args["team"], own = self.state.people[person]["team"], True
            calls.append((call["tool"], args))

        hand_to = list(plan.get("hand_to", []))
        if not hand_to and self.settings.hand_over:
            owners = {TOOLS[t][0] for t, _ in calls if t in TOOLS}
            hand_to = [o for o in owners if (agent, o) in HAND_OVERS_ALLOWED]
        if hand_to and not self.settings.hand_over:
            raise Refused("this platform has no hand-over between agents")
        if len(hand_to) > MAX_HAND_OVERS:
            raise Refused("stopped: more than three hand-overs in one request")
        for target in hand_to:
            token = exchange(token, target, self.settings.hand_over_identity)
            agent = target
            claims = read(token, GATEWAY)
            self.claims_seen.append(claims)
            self.span("invoke_agent", agent, claims["sub"])

        results = []
        for tool, args in calls:
            result, mine = await self.use(token, agent, tool, args)
            own = own or mine
            results.append(result)
        states = [r["status"] for r in results]
        status = next((s for s in ("refused", "waiting") if s in states), "answered")
        first = next((r for r in results if r["status"] == status), {"data": {}, "reason": ""})
        return Reply(status, first["data"], first["reason"], results), own

    async def use(self, token, agent, tool, args):
        result = {"tool": tool, "agent": agent, "status": "refused", "data": {}, "reason": ""}
        claims = read(token, GATEWAY)
        subject = claims["sub"]
        own = False
        try:
            if tool not in TOOLS:
                raise Refused("there is no such tool")
            owner, scope = TOOLS[tool][:2]
            if owner != agent:
                raise Refused(f"the {agent.replace('_', ' ')} agent does not have this tool")
            if scope not in claims["scope"].split():
                raise Refused("the pass for this run does not cover this tool")
            if next(VALIDATORS[tool].iter_errors(args), None):
                raise Refused("the arguments do not fit the tool's schema")
            if "person" in args:
                args = {**args, "person": self.state.person_id(args["person"])}
                if args["person"] == "me":
                    raise Refused("the arguments do not fit the tool's schema")
            why, own = decide(self.state, subject, tool, args)
            if why:
                raise Refused(why)
            passed_on = sign({"sub": subject, "act": claims["act"], "aud": toolserver.AUDIENCE, "scope": scope},
                             lifetime=60)
            raw = await self.call_server(passed_on, tool, args)
            data, holds_own = visible(self.state, subject, tool, raw)
            own = own or holds_own
            status = "waiting" if tool == "request_group_change" else "answered"
            result.update(status=status, data=data)
        except Refused as refusal:
            result["reason"] = str(refusal)
        self.span("execute_tool", agent, subject, **{"gen_ai.tool.name": tool,
                  "gen_ai.tool.call.id": f"call-{len(self.trace)}", "outcome": result["status"]})
        return result, own

    async def call_server(self, token, tool, args):
        answer = await self.session.call_tool(tool, args, meta={"token": token})
        if answer.isError:
            raise Refused(answer.content[0].text)
        return answer.structuredContent

    async def call_tool_server_with_audience(self, audience):
        """Show the tool server a pass made for somebody else and return what it says."""
        token = sign({"sub": "raj", "act": {"sub": "agent:access"}, "aud": audience, "scope": "access.read"})
        try:
            await self.call_server(token, "get_groups", {"person": "raj"})
        except Refused as refusal:
            return str(refusal)
        return ""


@asynccontextmanager
async def open_platform(settings):
    platform = Platform(settings)
    server = toolserver.build(platform, KEY)
    async with create_connected_server_and_client_session(server) as session:
        platform.session = session
        yield platform
