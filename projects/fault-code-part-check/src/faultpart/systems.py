"""The dealer's twelve systems, each its own MCP server with one tool, an input and an output schema."""

import asyncio
from dataclasses import asdict

from mcp import Client, types
from mcp.server.lowlevel import Server

from faultpart import search
from faultpart.world import COMPONENTS, FAILURES, build

NAMES = {
    "register": "machine register",
    "codebook": "fault code book",
    "manual": "service manual",
    "bulletins": "service bulletins",
    "parts": "parts list",
    "replaced": "replaced numbers",
    "stock_branch": "stock of this branch",
    "stock_other": "stock of other branches",
    "orders": "orders at the supplier",
    "history": "service history",
    "warranty": "warranty",
    "truck": "truck's own stock",
}


def obj(**properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


STR, INT, BOOL = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}


def many(items):
    return {"type": "array", "items": items}


PAGE = obj(page_id=STR, machine_type=STR, serial_from=INT, serial_to=INT, controller=STR, spn=INT, title=STR,
           body=many(obj(text=STR, failures=many(INT))), replaces=STR, withdraws=many(STR), open=BOOL)
SERIAL = obj(serial=STR)
NUMBERS = obj(numbers=many(STR))
PAPERS = obj(serial=STR, controller=STR)


def get_machine(a):
    m = build().machines.get(a["serial"])
    if not m:
        return {"found": False, "machine_type": "", "delivered": "", "hours": 0}
    return {"found": True, "machine_type": m.machine_type, "delivered": m.delivered.isoformat(),
            "hours": m.hours}


def look_up_codes(a):
    out = []
    for code in a["codes"]:
        c = COMPONENTS.get(code["spn"])
        known = bool(c) and c.controller == code["controller"] and code["fmi"] in c.actions
        out.append({"spn": code["spn"], "fmi": code["fmi"], "known": known,
                    "measured": c.name if known else "", "failure": FAILURES.get(code["fmi"], ""),
                    "first_step": c.measure if known else ""})
    return {"codes": out}


def _pages(source, a):
    machine = build().machines[a["serial"]]
    found = search.applicable(source, machine, a["controller"])
    return {"pages": [{**asdict(p), "body": [{"text": s.text, "failures": list(s.failures)} for s in p.body],
                       "withdraws": list(p.withdraws)} for p in found]}


def manual_pages(a):
    return _pages(build().pages, a)


def open_bulletins(a):
    return _pages(build().bulletins, a)


def parts_entries(a):
    parts = build().parts
    return {"parts": [
        {"number": n, "name": parts[n].name,
         "fits": [{"machine_type": t, "serial_from": x, "serial_to": y} for t, x, y in parts[n].fits]}
        for n in a["numbers"] if n in parts
    ]}


def replacements(a):
    replaced = build().replaced
    return {"replaced": [{"old": n, "new": replaced[n]} for n in a["numbers"] if n in replaced]}


def branch_stock(a):
    stock = build().stock
    return {"stock": [{"number": n, "pieces": stock[n][0], "shelf": stock[n][1]}
                      for n in a["numbers"] if n in stock]}


def other_branches(a):
    other = build().other_stock
    return {"stock": [{"number": n, "branch": b, "pieces": q}
                      for n in a["numbers"] for b, q in other.get(n, {}).items()]}


def supplier_orders(a):
    orders = build().orders
    return {"orders": [{"number": n, "due": orders[n]} for n in a["numbers"] if n in orders]}


def service_history(a):
    return {"entries": [{"date": d.isoformat(), "part": part, "text": text}
                        for d, part, text in build().history.get(a["serial"], [])]}


def warranty_terms(a):
    delivered = build().machines[a["serial"]].delivered
    until = delivered.replace(year=delivered.year + 3)
    return {"until": until.isoformat()}


def truck_stock(a):
    truck = build().truck
    return {"stock": [{"number": n, "pieces": truck.get(n, 0)} for n in a["numbers"]]}


STOCK_ROW = obj(number=STR, pieces=INT, shelf=STR)
CODE = obj(spn=INT, fmi=INT, controller=STR, active=BOOL)

# system: (tool name, description, input schema, output schema, handler)
TOOLS = {
    "register": ("get_machine", "Look a serial number up", SERIAL,
                 obj(found=BOOL, machine_type=STR, delivered=STR, hours=INT), get_machine),
    "codebook": ("look_up_codes", "What each code means", obj(codes=many(CODE)),
                 obj(codes=many(obj(spn=INT, fmi=INT, known=BOOL, measured=STR, failure=STR,
                                    first_step=STR))), look_up_codes),
    "manual": ("get_pages", "Manual pages for this serial number and controller", PAPERS,
               obj(pages=many(PAGE)), manual_pages),
    "bulletins": ("open_bulletins", "Open bulletins for this serial number and controller", PAPERS,
                  obj(pages=many(PAGE)), open_bulletins),
    "parts": ("get_parts", "Parts list entries", NUMBERS,
              obj(parts=many(obj(number=STR, name=STR,
                                 fits=many(obj(machine_type=STR, serial_from=INT, serial_to=INT))))),
              parts_entries),
    "replaced": ("get_replacements", "Numbers that have been replaced", NUMBERS,
                 obj(replaced=many(obj(old=STR, new=STR))), replacements),
    "stock_branch": ("get_stock", "Pieces and shelf in this branch", NUMBERS,
                     obj(stock=many(STOCK_ROW)), branch_stock),
    "stock_other": ("get_other_stock", "Pieces in other branches", NUMBERS,
                    obj(stock=many(obj(number=STR, branch=STR, pieces=INT))), other_branches),
    "orders": ("get_orders", "Open orders at the supplier", NUMBERS,
               obj(orders=many(obj(number=STR, due=STR))), supplier_orders),
    "history": ("get_history", "Work done on this machine", SERIAL,
                obj(entries=many(obj(date=STR, part=STR, text=STR))), service_history),
    "warranty": ("get_warranty", "How long the warranty runs", SERIAL, obj(until=STR), warranty_terms),
    "truck": ("get_truck_stock", "Pieces already on the truck", NUMBERS,
              obj(stock=many(obj(number=STR, pieces=INT))), truck_stock),
}


def server(system, silent=False):
    name, description, input_schema, output_schema, handler = TOOLS[system]

    async def list_tools(ctx, params):
        return types.ListToolsResult(tools=[types.Tool(
            name=name, description=description, input_schema=input_schema, output_schema=output_schema)])

    async def call_tool(ctx, params):
        if silent:
            await asyncio.sleep(60)  # the made-up outage: no reply before the caller's timeout
        result = handler(params.arguments)
        return types.CallToolResult(content=[types.TextContent(type="text", text=f"{name}: ok")],
                                    structured_content=result)

    return Server(f"dealer-{system}", on_list_tools=list_tools, on_call_tool=call_tool)


async def call(system, arguments, silent=False):
    """One call through a real client session; the client checks the result against the output schema."""
    async with Client(server(system, silent)) as client:
        result = await client.call_tool(TOOLS[system][0], arguments)
    if result.is_error or result.structured_content is None:
        raise RuntimeError(f"{system} answered with an error")
    return result.structured_content
