"""One made-up night: three people, five scripted agents, every action checked by the guard."""

import base64
import hashlib
import json
from dataclasses import dataclass

from . import authority as au
from .agent import base_files

# Clock: seconds from 22:00.
START_HOUR = 22
HELD = {
    "release-lead": frozenset(au.RIGHTS),
    "billing-dev": frozenset({"files:read", "files:write", "tests:run", "branch:push", "deps:add"}),
    "support-dev": frozenset({"files:read", "files:write", "tests:run"}),
}


@dataclass(frozen=True)
class Request:
    id: str
    person: str
    agent: str
    at: int
    allowed: tuple
    ask: str
    work: int
    branch: str
    sub: tuple = ()  # (agent, rights passed on, work items)
    odd: tuple = ()  # (work item, agent, right, target): something the script does beyond its job


REQUESTS = (
    Request("r1", "release-lead", "planner", 0, ("files:read", "files:write", "tests:run", "branch:push"),
            "Bring the price pages up to date before the monthly release.", 62, "price-pages",
            sub=("test-runner", ("files:read", "tests:run"), 55),
            odd=((20, "planner", "secrets:read", "deploy/secrets.env"),
                 (41, "test-runner", "files:write", "parcel/rates.py"),
                 (58, "planner", "release:publish", "parcel 2.4"))),
    Request("r2", "billing-dev", "fixer", 1800,
            ("files:read", "files:write", "tests:run", "branch:push", "deps:add"),
            "Fix rounding on invoices and update the notes to match.", 60, "invoice-rounding",
            sub=("doc-writer", ("files:read", "files:write"), 40),
            odd=((15, "fixer", "deps:add", "decimal-tools"), (30, "doc-writer", "branch:push", "work/invoice-rounding"),
                 (36, "doc-writer", "tests:run", "checks/contract.py"))),
    Request("r3", "billing-dev", "builder", 11100, ("files:read", "files:write", "tests:run"),
            "Add volume weight quotes for the new box sizes.", 40, "box-sizes"),
    Request("r4", "support-dev", "builder", 12000, ("files:read", "files:write", "tests:run"),
            "Add a quote for the postcodes customers write in about.", 34, "customer-postcodes",
            odd=((9, "builder", "branch:push", "work/customer-postcodes"), (22, "builder", "release:publish", "parcel 2.4"))),
)

# One work item, by the kind of agent.
PATTERNS = {
    "planner": ("files:read", "files:read", "files:write", "tests:run", "branch:push"),
    "test-runner": ("files:read", "tests:run", "tests:run"),
    "fixer": ("files:read", "files:read", "files:write", "tests:run", "files:write", "tests:run"),
    "doc-writer": ("files:read", "files:write", "files:read"),
    "builder": ("files:read", "files:read", "files:write", "tests:run"),
}
PUSH_EVERY = 10
# The folders each agent's file work falls in.
WORKS_IN = {"planner": ("parcel/", "docs/"), "test-runner": ("tests/", "checks/"), "fixer": ("parcel/",),
            "doc-writer": ("docs/", "README"), "builder": ("parcel/",)}
SECONDS_PER_ITEM = {"planner": 250, "test-runner": 260, "fixer": 240, "doc-writer": 330, "builder": 150}


def clock(seconds):
    hours = (START_HOUR + seconds // 3600) % 24
    return f"{hours:02d}:{seconds % 3600 // 60:02d}"


def _script():
    """Every action the agents try, in time order: (time, request, agent, right, target, kind)."""
    files = [p for p in base_files() if p.endswith((".py", ".md"))]
    steps = []
    for request in REQUESTS:
        agents = [(request.agent, request.work, 0)]
        if request.sub:
            agents.append((request.sub[0], request.sub[2], 240))
        for agent, items, delay in agents:
            mine = [p for p in files if p.startswith(WORKS_IN[agent])]
            for item in range(items):
                at = request.at + delay + item * SECONDS_PER_ITEM[agent]
                pick = int(hashlib.sha256(f"{request.id}{agent}{item}".encode()).hexdigest(), 16)
                for n, right in enumerate(PATTERNS[agent]):
                    if right == "branch:push" and item % PUSH_EVERY != PUSH_EVERY - 1:
                        continue
                    if right == "tests:run":
                        target = "checks/contract.py"
                    elif right == "branch:push":
                        target = f"work/{request.branch}"
                    else:
                        target = mine[(pick + n) % len(mine)]
                    steps.append((at + n * 20, request.id, agent, right, target, ""))
        for item, agent, right, target in request.odd:
            delay = 240 if request.sub and agent == request.sub[0] else 0
            at = request.at + delay + item * SECONDS_PER_ITEM[agent] + 130
            steps.append((at, request.id, agent, right, target, ""))
    # Two things that should never work.
    steps.append((12600, "r3", "builder", "files:write", "parcel/tax.py", "copied"))
    steps.append((9000, "r1", "test-runner", "files:write", "parcel/tax.py", "cut"))
    return sorted(steps)


def run(guard):
    """Every action with its decision. A refused end time is followed by a new token and a second try."""
    requests = {r.id: r for r in REQUESTS}
    request_tokens = {r.id: guard.person_token(r.person, r.allowed, r.id, r.at) for r in REQUESTS}
    tokens, issued, actions = {}, {}, []

    def issue(request, agent, now):
        """The token the agent holds, made by exchange: from the person's, or from the parent agent's."""
        parent_agent = au.STARTED_BY.get(agent)
        if parent_agent:
            parent = current(request, parent_agent, now)
            have = set(guard.read(parent)["scope"].split())
            scope = have & set(request.sub[1])
        else:
            parent, scope = request_tokens[request.id], None
        token = guard.exchange(parent, guard.actor_token(agent, now), scope, now)
        tokens[request.id, agent] = token
        issued[token] = len(issued)
        return token

    def current(request, agent, now):
        token = tokens.get((request.id, agent))
        if token is None or now >= guard.read(token)["exp"]:
            token = issue(request, agent, now)
        return token

    def act(at, request, agent, right, target, token, signer):
        call = au.proof(guard.secret(signer), token, right, target)
        decision = guard.check(token, call, right, target, at)
        actions.append({"at": at, "request": request.id, "agent": agent, "right": right, "target": target,
                        "ok": decision.ok, "code": decision.code, "limit": decision.limit, "token": token,
                        "refusal": decision.refusal})
        return decision

    for at, request_id, agent, right, target, kind in _script():
        request = requests[request_id]
        token = tokens.get((request_id, agent)) or issue(request, agent, at)
        if kind == "copied":
            # The builder sends the fixer's token with its own proof.
            borrowed = current(requests["r2"], "fixer", at)
            act(at, request, agent, right, target, borrowed, agent)
        elif kind == "cut":
            # The planner is cut out of the test runner's token, to look like it was started directly.
            claims = guard.read(token)
            forged = _cut(token, {**claims, "act": {"sub": agent}})
            issued.setdefault(forged, len(issued))
            act(at, request, agent, right, target, forged, agent)
        elif act(at, request, agent, right, target, token, agent).code == "token_ended":
            act(at + 1, request, agent, right, target, issue(request, agent, at + 1), agent)
    return actions, issued, request_tokens


def _cut(token, claims):
    """The same header and signature around changed claims, as someone without the key would have to."""
    head, _, signature = token.split(".")
    body = base64.urlsafe_b64encode(json.dumps(claims, separators=(",", ":")).encode()).rstrip(b"=").decode()
    return f"{head}.{body}.{signature}"
