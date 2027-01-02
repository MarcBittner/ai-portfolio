"""The two model steps: sort a request to an agent, then fill in the tool call."""

import json

from .catalog import AGENTS, TOOLS, company

SORT_FORM = '{"agent": "service_desk" | "people" | "access" | "none"}'
FILL_FORM = '{"calls": [{"tool": "<name>", "args": {...}}], "ask": "<question back, only when calls is empty>"}'


def _tool_lines(agent=None):
    return "\n".join(
        f"- {name} (agent {owner}): {text} Arguments: {json.dumps(schema)}"
        for name, (owner, _, _, text, schema) in TOOLS.items()
        if agent in (None, owner)
    )


def sort_instructions():
    agents = "\n".join(f"- {a}: {text}" for a, text in AGENTS.items())
    return (
        "You sort one request from an employee to the agent that handles it.\n"
        f"Agents:\n{agents}\nAll tools:\n{_tool_lines()}\n"
        "Answer none when no tool of any agent can do what is asked.\n"
        f"Answer with JSON only: {SORT_FORM}\n"
    )


def fill_instructions():
    people = "; ".join(f"{p['name']} (team {p['team']})" for p in company()["people"].values())
    return (
        "You fill in the tool calls for one request, using only the tools of the agent it was sorted to.\n"
        f"Today is Friday {company()['today']}. People: {people}.\n"
        'Write the person who asks as "me". Give one call for each thing asked. If a call cannot be filled in '
        "without asking the person something, make no call and ask. If no tool can do it, make no call.\n"
        f"Answer with JSON only: {FILL_FORM}\n"
    )


def request_line(req):
    asker = company()["people"][req["asker"]]
    return f"Asked by {asker['name']} (team {asker['team']}): {req['text']}"


def tool_list(agent):
    return f"Tools of the {agent} agent:\n{_tool_lines(agent)}\n"


def sort_prompt(req):
    return sort_instructions() + request_line(req) + "\n"


def fill_prompt(req, agent):
    return fill_instructions() + tool_list(agent) + request_line(req) + "\n"
