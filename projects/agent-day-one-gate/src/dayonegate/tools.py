"""The MCP tool server. The rule check is here, in front of the directory, so no caller can skip it."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from mcp.server import MCPServer

from . import data, gate
from .directory import BASE, Directory, add_member_body, user_body
from .reader import Reading

Group = Literal[tuple(data.ITEMS)]  # type: ignore[valid-type]


@dataclass
class Ticket:
    """What the server itself knows about a request. A caller names a target, never the facts."""

    hire: dict
    sender: str
    directory: Directory
    reading: Reading = field(default_factory=lambda: Reading([], None, "rules"))

    def facts(self, target: str) -> dict:
        hire, held = self.hire, self.directory.groups_of_hire()
        asked = [r for r in self.reading.requests if r.access == target]
        role = data.bundle(hire["department"])
        previous = hire.get("previous_department")
        duties = {data.ITEMS[g]["duty"] for g in {*role, *held} if data.ITEMS[g]["duty"]}
        wanted = self.reading.access_from
        return gate.facts(
            department=hire["department"], sender=self.sender, employment=hire["employment"],
            contract_end=hire.get("contract_end"), asked=bool(asked),
            quoted=bool(asked) and all(r.quoted for r in asked),
            before_start=bool(wanted) and wanted < hire["start_date"], duties=tuple(duties),
            old_role_held=bool(previous) and any(g in held for g in data.DEPARTMENTS[previous]))


def build_server(ticket: Ticket) -> MCPServer:
    server = MCPServer("day-one-tools", log_level="WARNING")
    directory = ticket.directory

    def judge(verb: str, target: str, method: str, path: str, body: dict) -> tuple[bool, dict]:
        verdict = gate.decide(verb, target, ticket.facts(target))
        hire = ticket.hire
        answer = {
            "status": "done" if verdict.allowed else "waiting",
            "rule": verdict.rules[0], "also": verdict.rules[1:] if not verdict.allowed else [],
            "waits": "" if verdict.allowed else gate.waits_for(
                verdict.rules[0], target, hire["department"], hire.get("previous_department")),
            "audit": {
                "agent": data.AGENT["name"], "owner": data.AGENT["owner"],
                "asked_by": data.manager(ticket.sender), "rule": verdict.rules[0]["id"],
                "time": datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC"),
                "request": {"method": method, "path": path, "body": body},
                "sent": False, "response": None,
            },
        }
        return verdict.allowed, answer

    async def send(answer: dict, method: str, path: str, body: dict) -> int:
        response = await directory.send(method, path, json=body)
        answer["audit"]["sent"] = True
        answer["audit"]["response"] = response.status_code
        return response.status_code

    @server.tool()
    async def create_account() -> dict[str, Any]:
        """Create the new hire's account: SCIM POST /Users."""
        path, body = f"{BASE}/Users", user_body(ticket.hire)
        allowed, answer = judge("create_account", "account", "POST", path, body)
        if await directory.user_id():
            answer["status"] = "already" if allowed else answer["status"]
        elif allowed and await send(answer, "POST", path, body) == 409:
            answer["status"] = "already"
        return answer

    @server.tool()
    async def add_to_group(group: Group) -> dict[str, Any]:
        """Give the new hire one access: SCIM PATCH /Groups/{group}."""
        user = await directory.user_id()
        path, body = f"{BASE}/Groups/{group}", add_member_body(user or "id-of-the-new-account")
        allowed, answer = judge("add_group", group, "PATCH", path, body)
        if group in directory.groups_of_hire():
            answer.update(status="already", waits="", also=[])
        elif allowed and user:
            await send(answer, "PATCH", path, body)
        elif allowed:
            answer.update(status="waiting", waits=data.manager(ticket.hire["department"]), rule={
                "id": "account-first", "text": "There is no account to give this to yet."})
        return answer

    @server.tool()
    async def order_laptop() -> dict[str, Any]:
        """Order the laptop that is standard for the role."""
        hire = ticket.hire
        model = data.CATALOG["laptops"][hire["department"]]
        body = {"model": model, "for": data.username(hire), "needed_by": hire["start_date"]}
        allowed, answer = judge("order_laptop", "laptop", "ORDER", "laptop order book", body)
        if allowed and data.username(hire) in directory.laptops:
            answer["status"] = "already"
        elif allowed:
            directory.laptops[data.username(hire)] = model
            answer["audit"]["sent"] = True
        return answer

    return server
