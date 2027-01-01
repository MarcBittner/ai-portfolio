"""The MCP server: three typed tools. The firm and the permissions come from the token, never from an argument."""

import logging
import os
import secrets
import time
from typing import Annotated, Literal

import jwt
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp_types import CallToolResult, TextContent
from pydantic import BaseModel, Field

from oneanswer import contract as signs
from oneanswer import metric, seed
from oneanswer.lake import Lake

BASE = os.environ.get("PUBLIC_URL", "http://localhost:8080").rstrip("/")
RESOURCE = f"{BASE}/mcp"
COUNT, NAMES = "metrics:count", "people:read"
_KEY = secrets.token_bytes(32)
log = logging.getLogger("oneanswer.tools")

Course = Literal["yearly"]
Short = Annotated[str, Field(max_length=80)]


def mint(firm: str, chosen: signs.Signs, load: str, scopes: list[str] | None = None,
         audience: str = RESOURCE) -> str:
    """A short-lived token for one agent of one firm. It also names which visitor's copy of the definitions it reads."""
    return jwt.encode({"sub": f"{firm}-training-agent", "firm": firm, "aud": audience,
                       "scope": " ".join([COUNT] if scopes is None else scopes), "exp": int(time.time()) + 60,
                       "copy": {"finished": chosen.finished, "window": chosen.window, "sign": chosen.sign,
                                "load": load}}, _KEY, algorithm="HS256")


class _Verifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            claims = jwt.decode(token, _KEY, algorithms=["HS256"], audience=RESOURCE,
                                options={"require": ["exp", "aud", "sub"]})
        except jwt.InvalidTokenError:
            return None
        return AccessToken(token=token, client_id=claims["sub"], scopes=claims["scope"].split(),
                           expires_at=claims["exp"], resource=claims["aud"], claims=claims)


class Person(BaseModel):
    staff_no: str
    clinic: str


class Group(BaseModel):
    clinic: str
    finished: int | None
    of: int | None
    withheld: str | None


class Reply(BaseModel):
    allowed: bool
    reason: str
    message: str
    firm: str
    log_line: str
    value: int | None = None
    of: int | None = None
    definition: str | None = None
    first_day: str | None = None
    through: str | None = None
    table: str | None = None
    load: dict | None = None
    groups: list[Group] | None = None
    people: list[Person] | None = None
    columns: dict[str, str] | None = None
    before_last_load: int | None = None
    rows_read: int = 0
    files_opened: int = 0


def _reply(tool: str, body: dict) -> CallToolResult:
    claims = get_access_token().claims
    body = {"rows_read": 0, "files_opened": 0, **body, "firm": seed.FIRMS[claims["firm"]][0]}
    result = "answered" if body["allowed"] else "refused"
    body["log_line"] = (f"{seed.NOW:%Y-%m-%dT%H:%MZ} agent={claims['sub']} tool={tool} scope=\"{claims['scope']}\" "
                        f"result={result} reason={body['reason']} rows_read={body['rows_read']} "
                        f"files_opened={body['files_opened']}")
    log.info(body["log_line"])
    return CallToolResult(content=[TextContent(type="text", text=f"{body['message']}\n{body['log_line']}")],
                          structured_content=body, is_error=not body["allowed"])


def _refused(tool: str, reason: str, message: str) -> CallToolResult:
    return _reply(tool, {"allowed": False, "reason": reason, "message": message})


def _copy() -> tuple[str, str, dict]:
    claims = get_access_token().claims
    copy = claims["copy"]
    chosen = signs.Signs(copy["finished"], copy["window"], copy["sign"])
    return claims["firm"], copy["load"], signs.for_signs(chosen)


def build(lake: Lake | None = None) -> MCPServer:
    mcp = MCPServer("training-completions", token_verifier=_Verifier(), log_level="WARNING", auth=AuthSettings(
        issuer_url=BASE, resource_server_url=RESOURCE, required_scopes=[COUNT], validate_token_resource=True))

    @mcp.tool()
    def count_completions(course: Course, group_by: Literal["none", "clinic"], dataset: Short,
                          firm: Short) -> Annotated[CallToolResult, Reply]:
        """How many employed nurses finished a course, by the definition in the data contract."""
        own, load, contract = _copy()
        tool = "count_completions"
        if firm.strip().casefold() not in {"own", own, seed.FIRMS[own][0].casefold()}:
            return _refused(tool, "other_firm", f"Refused. This token opens only the rows of {seed.FIRMS[own][0]}. "
                                                "Nothing of another firm was read.")
        if dataset != signs.CURATED:
            name = "The old table EXP_07" if dataset == "EXP_07" else "That table"
            return _refused(tool, "no_definition", f"Refused. {name} has no description: nobody wrote down what its columns mean. "
                                             "You may not guess.")
        return _reply(tool, metric.count(lake, load, own, contract, group_by))

    @mcp.tool()
    def list_people(course: Course, status: Literal["finished", "not_finished"]) -> Annotated[CallToolResult, Reply]:
        """Staff numbers of nurses by status. Needs the permission people:read."""
        own, load, contract = _copy()
        if NAMES not in get_access_token().scopes:
            return _refused("list_people", "scope", "Refused. This agent's token lets it count, not list people: "
                                                    f"it lacks the permission {NAMES}.")
        definition = signs.definition(contract)
        if definition is None:
            return _refused("list_people", "no_definition", metric.NO_DEFINITION)
        rows, files = lake.curated(own, load)
        through = lake.state(load).through
        done = rows[definition.column].is_between(definition.first_day(through), through).fill_null(False)
        keep = done if status == "finished" else ~done
        people = rows.filter(keep & (rows["job_title"] == "nurse") & rows["employed"])
        smallest = signs.setting(contract, "smallestGroup")
        if people.height < smallest:
            return _refused("list_people", "small_group", f"Not given. Fewer than {smallest} people are in the group.")
        return _reply("list_people", {
            "allowed": True, "reason": "answered", "message": f"{people.height} people.", "rows_read": rows.height,
            "files_opened": len(files),
            "people": [{"staff_no": r["staff_no"], "clinic": r["home_clinic"]} for r in people.to_dicts()]})

    @mcp.tool()
    def describe_dataset(dataset: Short) -> Annotated[CallToolResult, Reply]:
        """The descriptions on a dataset: what each column means, from the data contract."""
        _, _, contract = _copy()
        if dataset != signs.CURATED:
            return _refused("describe_dataset", "no_definition", "Refused. That table has no description. You may not guess.")
        definition = signs.definition(contract)
        columns = {p["name"]: p["description"] for p in signs.table(contract, dataset)["properties"]}
        return _reply("describe_dataset", {
            "allowed": True, "reason": "answered", "message": "What each column of this table means.", "columns": columns,
            "definition": definition.sentence if definition else None})

    return mcp
