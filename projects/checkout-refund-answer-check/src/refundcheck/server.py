"""The MCP server. The helper reaches the order and the terms only through these four tools."""

import jsonschema
from mcp import Client
from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel

from .orders import ORDERS, day, gaps, terms_of
from .terms import WORDINGS, illness_sentence

SUBJECTS = ("illness", "transport", "jury", "mind", "organiser", "other_reason", "people", "known", "deadline",
            "what_is_it", "amount")
COLLEAGUE = "Robin, on the terms desk"


class Order(BaseModel):
    item: str
    product: str
    country: str
    bought_on: str
    asked_on: str
    event: str
    event_date: str
    currency: str
    people_on_order: list[str]


class Clause(BaseModel):
    number: str
    title: str
    text: str


class Clauses(BaseModel):
    terms: str
    clauses: list[Clause]


class Approved(BaseModel):
    clause: str
    text: str


class Sentences(BaseModel):
    terms: str
    sentences: list[Approved]
    gaps: dict[str, str]


class Handover(BaseModel):
    colleague: str
    question: str
    reasons: list[str]


def _order(order_id: str) -> dict:
    if order_id not in ORDERS:
        raise ValueError("There is no such order.")
    return ORDERS[order_id]


def build_server() -> MCPServer:
    server = MCPServer("refund-terms")

    @server.tool()
    def get_order(order_id: str) -> Order:
        """The buyer's order: what was bought, where and on which day."""
        o = _order(order_id)
        return Order(item=o["item"], product=o["product"], country=o["country"], bought_on=day(o["bought"]),
                     asked_on=day(o["asked"]), event=o["event"], event_date=day(o["event_date"]),
                     currency=o["currency"], people_on_order=o["named"])

    @server.tool()
    def find_clause(order_id: str, subjects: list[str], question: str = "") -> Clauses:
        """Clauses on these subjects, from the one version of the terms this order bought."""
        # The version is fixed here, before anything is searched.
        version = terms_of(_order(order_id))
        found = [c for c in version.clauses if set(c.subjects) & set(subjects)]
        return Clauses(terms=version.label,
                       clauses=[Clause(number=c.number, title=c.title, text=c.text) for c in found])

    @server.tool()
    def approved_sentences(order_id: str, clause_numbers: list[str], wording: str) -> Sentences:
        """The approved sentences for these clauses, with the values their named gaps may hold."""
        order = _order(order_id)
        if wording not in WORDINGS:
            raise ValueError("There is no such wording.")
        version = terms_of(order)
        out = []
        for c in version.clauses:
            if c.number not in clause_numbers:
                continue
            if c.number == "3":
                out.append(Approved(clause=c.number, text=illness_sentence(version.set_id, wording).text))
            out.extend(Approved(clause=c.number, text=s.text) for s in c.sentences)
        return Sentences(terms=version.label, sentences=out, gaps=gaps(order))

    @server.tool()
    def hand_to_person(order_id: str, question: str, reasons: list[str]) -> Handover:
        """Give the question to a named colleague."""
        _order(order_id)
        return Handover(colleague=COLLEAGUE, question=question[:500], reasons=reasons)

    return server


async def call(client: Client, tool: str, arguments: dict) -> dict:
    """Call a tool and hold its result to the output schema it declared."""
    schema = next(t.output_schema for t in (await client.list_tools()).tools if t.name == tool)
    result = await client.call_tool(tool, arguments)
    if result.is_error or result.structured_content is None:
        raise RuntimeError(f"The tool {tool} gave no result.")
    jsonschema.validate(result.structured_content, schema)
    return result.structured_content
