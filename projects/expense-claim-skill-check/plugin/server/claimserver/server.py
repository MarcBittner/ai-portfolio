"""The MCP server: five tools, each with an output schema the SDK checks every result against."""

import mcp.types as types
from mcp.server.lowlevel import Server

from .core import ACTIONS, Refusal, Store

S, N, I, B = {"type": "string"}, {"type": "number"}, {"type": "integer"}, {"type": "boolean"}
NS = {"type": ["string", "null"]}


def obj(**props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def rows(item):
    return {"type": "array", "items": item}


CLAIM_ID = {"type": "string", "maxLength": 8, "description": "Claim number, such as C01"}
DATE = {"type": "string", "maxLength": 10, "description": "YYYY-MM-DD"}
DECIDED = obj(line=I, action={"type": "string", "enum": list(ACTIONS)},
              amount_usd={"type": "number", "minimum": 0, "description": "US dollars to pay for this line; 0 for stop and ask"},
              rule={"type": "string", "maxLength": 8, "description": "Rule number, such as TR-1"},
              reason={"type": "string", "maxLength": 300, "description": "One plain sentence for the manager"})

TOOLS = {
    "get_claim": ("One claim with its lines. receipt_file is a picture to open and read.", obj(claim=CLAIM_ID),
                  obj(claim=S, employee=S, title=S, submitted=S,
                      approved_beforehand=rows({"type": "object"}),
                      lines=rows(obj(line=I, date=S, what=S, claimed_usd=N, people=I, note=S, receipt_file=NS)))),
    "earlier_claims": ("Claims already paid or filed, by anybody, with the same shop, date and amount.",
                       obj(shop={"type": "string", "maxLength": 80}, date=DATE, amount_usd=N),
                       obj(matches=rows(obj(claim=S, employee=S, shop=S, date=S, amount_usd=N, state=S)))),
    "exchange_rate": ("US dollars for one unit of a currency on a day. The table is invented.",
                      obj(currency={"type": "string", "maxLength": 3}, date=DATE),
                      obj(currency=S, date=S, usd_per_unit=N, source=S)),
    "submit_decision": ("Send every line of the claim exactly once. The claim then waits for the manager.",
                        obj(claim=CLAIM_ID, lines=rows(DECIDED)),
                        obj(claim=S, state=S, payable_usd=N, next=S)),
    "pay_claim": ("Pay a claim. Refused until a manager has said yes on the page.", obj(claim=CLAIM_ID),
                  obj(claim=S, paid_usd=N, approved_by=S, paid_at=S, fingerprint=S, already_paid=B)),
}


def run_tool(store: Store, name, a):
    if name == "get_claim":
        return store.get_claim(a["claim"])
    if name == "earlier_claims":
        return store.earlier_claims(a["shop"], a["date"], a["amount_usd"])
    if name == "exchange_rate":
        return store.exchange_rate(a["currency"], a["date"])
    if name == "submit_decision":
        return store.submit_decision(a["claim"], a["lines"])
    if name == "pay_claim":
        return store.pay_claim(a["claim"])
    raise Refusal(f"There is no tool {name!r}.")


def build_server(store: Store, on_call=None) -> Server:
    server = Server("expense-claims")

    @server.list_tools()
    async def list_tools():
        return [types.Tool(name=n, description=d, inputSchema=i, outputSchema=o) for n, (d, i, o) in TOOLS.items()]

    @server.call_tool()
    async def call_tool(name, arguments):
        # A raised exception reaches the caller as a tool result with isError set.
        try:
            result = run_tool(store, name, arguments)
        except Refusal as refusal:
            if on_call:
                on_call(name, arguments, {"refused": str(refusal)})
            raise
        if on_call:
            on_call(name, arguments, result)
        return result

    return server
