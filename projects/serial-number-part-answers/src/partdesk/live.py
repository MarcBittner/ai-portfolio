"""The MCP client the page uses, and the answer a script gives from live tool calls without a model."""

import json

from mcp.client import Client

from . import checks, rules, skill
from .catalog import PARTS
from .mcp_server import api_url


async def tool_list() -> list[dict]:
    async with Client(f"{api_url()}/mcp") as client:
        listed = await client.list_tools()
    return [
        {"name": t.name, "description": t.description, "input_schema": t.input_schema}
        for t in listed.tools
    ]


async def lookup(serial: str, part_type: str) -> dict:
    calls: list[dict] = []

    async with Client(f"{api_url()}/mcp") as client:

        async def call(name: str, **arguments: str):
            done = await client.call_tool(name, arguments)
            text = done.content[0].text
            result = text if done.is_error else json.loads(text)
            calls.append({"tool": name, "arguments": arguments, "result": result, "is_error": bool(done.is_error)})
            return None if done.is_error else result

        order = stock = None
        why = ""
        machine = await call("check_serial", serial_number=serial)
        if machine is None:
            why = f"{calls[-1]['result']} No part can be confirmed. Ask for a photo of the nameplate."
        else:
            found = await call("search_parts", model=machine["model"], part_type=part_type)
            if found is None:
                why = calls[-1]["result"]
            else:
                command, printed = skill.pick(serial, found["parts"])
                calls.append(
                    {"tool": "Skill script", "arguments": {"command": command}, "result": printed, "is_error": False}
                )
                order = checks.part_in(printed) if printed.startswith("ORDER: ") else None
                if order is None or order not in PARTS:
                    order, why = None, printed
                else:
                    held = await call("get_stock", part_number=order)
                    why = rules.expected(serial, part_type).reason
                    if held is None:
                        why += " The warehouse system did not answer, so stock is unknown."
                    else:
                        stock = held["on_hand"]
                        if stock == 0:
                            why += " None is on the shelf, so it has to be back-ordered."
    answer = (
        f"{why}\nORDER: {order or 'none'}\nALTERNATIVE: none\nSTOCK: {'unknown' if stock is None else stock}"
    )
    return {"calls": calls, "answer": answer}
