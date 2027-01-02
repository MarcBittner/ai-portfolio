"""Sends a run's recorded tool calls to the live MCP server again and compares what comes back."""

import json
import shlex

from claimserver.server import build_server
from mcp.shared.memory import create_connected_server_and_client_session as connect

from . import instructions

# Differ from press to press by design.
CLOCK = ("paid_at", "fingerprint")


def _program():
    import importlib.util
    path = instructions.skill_dir("chapters-and-program") / "scripts" / "check_claim.py"
    spec = importlib.util.spec_from_file_location("check_claim", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _rerun_program(call):
    """The same program on the same facts. None when the recorded command is not a plain run of it."""
    try:
        words = shlex.split(call["input"]["command"])
        if len(words) != 3 or words[0] != "python3" or not words[1].endswith("/scripts/check_claim.py"):
            return None
        return _program().check(json.loads(words[2]))
    except (ValueError, KeyError):
        return None


async def call(store, name, arguments):
    async with connect(build_server(store)) as session:
        result = await session.call_tool(name, arguments)
    if result.isError:
        return True, result.content[0].text
    return False, result.structuredContent


def _same(live, recorded):
    if isinstance(live, dict) and isinstance(recorded, dict):
        return {k: v for k, v in live.items() if k not in CLOCK} == {k: v for k, v in recorded.items() if k not in CLOCK}
    return live == recorded


async def replay(store, run):
    """Returns the name of the first call whose live result differs from the recorded one, or None."""
    async with connect(build_server(store)) as session:
        for step in run["tool_calls"]:
            name = step["tool"]
            if name == "Bash":
                live = _rerun_program(step)
                if live is not None and not step["error"] and not _same(live, step["result"]):
                    return "the program that does the sums"
                continue
            if name == "Read":
                continue
            result = await session.call_tool(name, step["input"])
            if result.isError != step["error"]:
                return name
            if not step["error"] and not _same(result.structuredContent, step["result"]):
                return name
    return None


def how(run):
    return {"files": run["files_opened"], "tools": [c["tool"] for c in run["tool_calls"]],
            "words": run["words_read"]}
