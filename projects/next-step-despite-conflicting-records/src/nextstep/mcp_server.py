"""The only way the drafting agent reads. Two tools, both read only: nothing here sends or writes."""

from __future__ import annotations

import logging
from typing import Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel

from .desk import Desk

logging.getLogger("mcp").setLevel(logging.CRITICAL)
Setting = Literal["salesforce", "latest", "proven"]


class Record(BaseModel):
    fact: str
    value: str
    system: str
    field: str
    who: str
    entered: str
    true_as_of: str
    quote: str
    rank: int = 1


class Fact(BaseModel):
    key: str
    text: str
    record: Record


class FirmFacts(BaseModel):
    firm: str
    claims: list[Record]


class Proposal(BaseModel):
    firm: str
    setting: Setting
    step: Literal["call", "mail", "answer", "wait", "pass", "close", "ask"]
    person: str | None
    until: str | None
    sentence: str
    rule: str
    why: str
    disagreements: list[str]
    facts: list[Fact]
    mail_allowed: bool
    version: str


def build_server(desk: Desk) -> MCPServer:
    server = MCPServer("next-step", log_level="CRITICAL")
    read_only = ToolAnnotations(read_only_hint=True)

    def check(firm: str) -> None:
        if firm not in desk.firm_names:
            raise ToolError("Unknown firm.")

    @server.tool(annotations=read_only)
    def get_firm_facts(firm: str, setting: Setting = "proven", new_entry: bool = False) -> FirmFacts:
        """Every claim the three systems make about one firm, with its source and its rank under the setting."""
        check(firm)
        return FirmFacts(firm=firm, claims=desk.records(firm, setting, new_entry))

    @server.tool(annotations=read_only)
    def propose_next_step(firm: str, setting: Setting = "proven", new_entry: bool = False) -> Proposal:
        """The seller's next step, chosen by fixed rules, with the facts a draft may use."""
        check(firm)
        return Proposal(**desk.propose(firm, setting, new_entry))

    return server


def main() -> None:
    build_server(Desk()).run()


if __name__ == "__main__":
    main()
