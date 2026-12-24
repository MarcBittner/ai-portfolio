"""The library over MCP. It can read. Approving is not offered: an assistant cannot approve its own repair."""
import os
from collections.abc import Callable
from typing import Annotated

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field

from .libraries import Libraries
from .serve import Reply
from .service import Service

LOCAL = ["127.0.0.1", "localhost", "[::1]"]


class Builds(BaseModel):
    current: str
    builds: list[str]
    facts: dict[str, list[str]]


def server(library: Callable[[Context], Service]) -> MCPServer:
    mcp = MCPServer("support-answer-replay", instructions=(
        "Ask for the steps that solve a customer's problem on one exact app build. Repeat the steps as they are. "
        "If the status is 'question', ask the customer and call again with the fact and the conversation_id. "
        "If there is no verified answer, say so and do not make up steps."))

    @mcp.tool()
    def get_verified_steps(
        ctx: Context,
        question: Annotated[str, Field(min_length=1, max_length=300, description="The customer's problem in words")],
        build: Annotated[str, Field(max_length=40, description="Exact app build, such as 8.4.0")],
        facts: Annotated[dict[str, str] | None, Field(description="Known facts, such as {\"plan\": \"prepaid\"}. "
                                                      "Use \"unknown\" when the customer cannot say.")] = None,
        conversation_id: Annotated[str | None, Field(max_length=64, description="From the last question")] = None,
    ) -> Reply:
        """Steps with evidence that they reach their goal on this build, one follow-up question, or an honest no."""
        try:
            return library(ctx).ask(question, build, facts, conversation_id)
        except ValueError as e:
            # Any other exception type reaches the client without its reason.
            raise ToolError(str(e)) from e

    @mcp.tool()
    def list_builds(ctx: Context) -> Builds:
        """The app builds in the library and the customer facts that can change an answer."""
        o = library(ctx).overview()
        return Builds(current=o["current"], builds=[b["build"] for b in o["builds"]],
                      facts={k: v["values"] for k, v in o["facts"].items()})

    return mcp


def from_address(libraries: Libraries) -> Callable[[Context], Service]:
    """/mcp reads the untouched sample library, /mcp?library=NAME the copy of one visitor."""
    def library(ctx: Context) -> Service:
        name = ctx.request_context.request.query_params.get("library")
        found = libraries.named(name) if name else libraries.sample
        if found is None:
            raise ToolError("This copy of the library is no longer kept. Open the page for a new address.")
        return found
    return library


def security() -> TransportSecuritySettings:
    """The SDK refuses any Host it was not told about. PUBLIC_HOSTS names the addresses this runs behind."""
    public = [h.strip() for h in os.environ.get("PUBLIC_HOSTS", "").split(",") if h.strip()]
    return TransportSecuritySettings(
        allowed_hosts=[x for h in LOCAL for x in (h, f"{h}:*")] + [x for h in public for x in (h, f"{h}:*")],
        allowed_origins=[f"http://{h}:*" for h in LOCAL] + [f"https://{h}" for h in public])
