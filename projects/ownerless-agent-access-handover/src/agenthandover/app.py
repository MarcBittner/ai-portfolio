"""The public app: the page and the few actions a visitor can take."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import services
from .agent_runs import AgentClient, allowed_count
from .data import AGENTS, RIGHTS
from .internal import Loopback
from .registry import Agent, NotConfirmable, OutOfOrder, World, Worlds
from .signin import SignInServer

STATIC = Path(__file__).parent / "static"
COOKIE = "visitor"


class Handover(BaseModel):
    rights: list[str] = Field(max_length=len(RIGHTS))


class Seen(BaseModel):
    last_seen: str = Field(max_length=64, pattern="^[0-9a-f]{64}$")


def create_app() -> FastAPI:
    worlds = Worlds()
    signin = SignInServer(worlds)
    loopback = Loopback(lambda base_url: services.build(signin, base_url))

    @asynccontextmanager
    async def lifespan(_app):
        loopback.start()
        yield
        loopback.stop()

    app = FastAPI(title="Agent handover", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.worlds, app.state.loopback = worlds, loopback  # for the tests
    app.state.public_keys = signin.public_keys

    def visitor_world(request: Request, response: Response) -> World:
        world = worlds.get(request.cookies.get(COOKIE))
        if not world:
            world = worlds.new()
            response.set_cookie(COOKIE, world.visitor, httponly=True, samesite="lax")
        return world

    def act(request: Request, response: Response, key: str, step) -> dict:
        world = visitor_world(request, response)
        agent = world.agents.get(key)
        if not agent:
            raise HTTPException(404, "There is no such agent.")
        with world.lock, httpx.Client(timeout=10, trust_env=False) as http:
            try:
                step(AgentClient(loopback.url, world, agent, http), agent)
            except OutOfOrder:
                raise HTTPException(
                    409, "This step does not fit the agent's state. Reload the page."
                ) from None
            except NotConfirmable as error:
                raise HTTPException(422, str(error)) from None
            except httpx.TimeoutException:
                raise HTTPException(
                    424, "A service did not answer in time. Reset the sample data and try again."
                ) from None
            return show(agent)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/state")
    def state(request: Request, response: Response):
        world = visitor_world(request, response)
        return {
            "yesterday": (datetime.now(UTC) - timedelta(days=1)).date().isoformat(),
            "agents": [show(agent) for agent in world.agents.values()],
        }

    @app.post("/api/reset")
    def reset(request: Request, response: Response):
        worlds.drop(request.cookies.get(COOKIE))
        world = worlds.new()
        response.set_cookie(COOKIE, world.visitor, httponly=True, samesite="lax")
        return {"status": "reset"}

    @app.post("/api/agents/{key}/calls")
    def calls(key: str, request: Request, response: Response):
        def step(client: AgentClient, agent: Agent):
            agent.require("found")
            client.fetch_token()
            client.run("Owner gone", same_token=False, extra=[])
            agent.stage = "checked"
            agent.history.add(f"Checked after the owner left: {allowed_count(agent.runs[-1])} "
                              "of 5 calls were still allowed.")

        return act(request, response, key, step)

    @app.post("/api/agents/{key}/pause")
    def pause(key: str, request: Request, response: Response):
        def step(client: AgentClient, agent: Agent):
            agent.require("checked")
            client.withdraw_token()
            agent.stage = "paused"
            refused = client.try_new_token_while_paused()
            client.run("Paused", same_token=True, extra=[refused])
            agent.history.add(f"Paused and its token withdrawn: {allowed_count(agent.runs[-1])} "
                              "of 5 calls allowed.")

        return act(request, response, key, step)

    @app.post("/api/agents/{key}/handover")
    def handover(key: str, body: Handover, request: Request, response: Response):
        def step(client: AgentClient, agent: Agent):
            agent.require("paused")
            kept = agent.confirm(body.rights)
            dropped = [r for r in agent.rights if r not in kept]
            old_token, old_secret = agent.held_token, agent.secret
            client.renew_secret()
            agent.rights, agent.stage = kept, "handed_over"
            agent.version += 1
            client.fetch_token()
            old = client.call(0, old_token)
            old["title"] = "The old token from before the pause"
            client.run("New owner", same_token=False,
                       extra=[old, client.try_old_secret(old_secret)])
            agent.history.add(
                f"Handed to the analyst's team lead, version {agent.version}. Kept: "
                f"{_words(kept)}. Dropped: {_words(dropped) if dropped else 'nothing'}. "
                "Password changed."
            )
            agent.history.add(f"Checked with the new token: {allowed_count(agent.runs[-1])} "
                              "of 5 calls allowed.")

        return act(request, response, key, step)

    @app.post("/api/agents/{key}/check-history")
    def check_history(key: str, body: Seen, request: Request, response: Response):
        world = visitor_world(request, response)
        agent = world.agents.get(key)
        if not agent:
            raise HTTPException(404, "There is no such agent.")
        with world.lock:
            history = agent.history
            return {**history.check(history.lines, body.last_seen),
                    "trial": history.trial_with_a_changed_copy()}

    return app


def _words(rights: list[str]) -> str:
    return ", ".join(RIGHTS[r] for r in rights)


def show(agent: Agent) -> dict:
    """What the page is allowed to see: no token, password or internal id."""
    spec = AGENTS[agent.key]
    owner = {"handed_over": "The analyst's team lead"}.get(agent.stage, "A security analyst")
    token = agent.held_claims or {"rights": [], "expires": 0}
    return {
        "key": agent.key,
        "name": spec["name"],
        "does": spec["does"],
        "stage": agent.stage,
        "version": agent.version,
        "owner": owner,
        "owner_left": (datetime.now(UTC) - timedelta(days=1)).date().isoformat(),
        "rights": [{"key": r, "label": RIGHTS[r]} for r in agent.rights],
        "token": {
            "rights": [RIGHTS[r] for r in token["rights"]],
            "good_until": datetime.fromtimestamp(token["expires"], UTC).strftime("%H:%M UTC"),
        },
        "runs": agent.runs,
        "history": agent.history.lines,
    }
