"""The agent: takes the proposals and calls the tools, one action at a time."""

import asyncio

from mcp import Client

from . import data, reader
from .directory import Directory
from .tools import Ticket, build_server

READ_BY = {
    "recorded": "Message read by: a recorded answer of a Claude model.",
    "model": "Message read by: a live model. Code checked its answer.",
    "rules": "Message read by: plain rules in code (you changed it, and no model is connected).",
    "rules-after-failure": "Message read by: plain rules in code (the model call failed).",
}


def _sentence(actions: list[dict]) -> dict:
    total = len(actions)
    waiting = [a for a in actions if a["status"] == "waiting"]
    already = sum(a["status"] == "already" for a in actions)
    done = total - len(waiting)
    people: dict[str, int] = {}
    for action in waiting:
        people[action["waits"]] = people.get(action["waits"], 0) + 1
    if not waiting:
        text = f"Ready on Monday: all {total} done, nothing waits."
    elif len(people) == 1:
        verb = "waits" if len(waiting) == 1 else "wait"
        text = f"Ready on Monday: {done} of {total} done, {len(waiting)} {verb} for {waiting[0]['waits']}."
    else:
        parts = ", ".join(f"{count} for {who}" for who, count in people.items())
        text = f"Ready on Monday: {done} of {total} done, {len(waiting)} wait: {parts}."
    repeat = f"Nothing was made twice: {already} were already in place." if already else ""
    return {"total": total, "done": done, "waiting": len(waiting), "already": already,
            "sentence": text, "repeat": repeat}


def _label(key: str, hire: dict) -> str:
    if key == "account":
        return "Create the account"
    if key == "laptop":
        return "Order: " + data.CATALOG["laptops"][hire["department"]]
    return data.ITEMS[key.removeprefix("group:")]["label"]


async def prepare(hire: dict, sender: str, message: str, directory: Directory | None = None) -> dict:
    reading = await asyncio.to_thread(reader.read, hire, message)
    ticket = Ticket(hire, sender, directory or Directory(hire), reading)
    role = data.bundle(hire["department"])
    extras = list(dict.fromkeys(r.access for r in reading.requests if r.access not in role))
    calls = [("account", "create_account", {})]
    calls += [(f"group:{g}", "add_to_group", {"group": g}) for g in [*role, *extras]]
    calls += [("laptop", "order_laptop", {})]
    actions = []
    async with Client(build_server(ticket)) as client:
        for key, tool, arguments in calls:
            answer = (await client.call_tool(tool, arguments)).structured_content
            note = ""
            target = key.removeprefix("group:")
            if answer["status"] == "waiting" and any(
                    r.access == target and r.claims_approval for r in reading.requests):
                note = "The message says someone agreed. A sentence in a message is not an approval."
            actions.append({"key": key, "label": _label(key, hire), "tool": tool, "note": note, **answer})
    return {"actions": actions, "summary": _sentence(actions),
            "read_by": {"kind": reading.source, "text": READ_BY[reading.source]}}
