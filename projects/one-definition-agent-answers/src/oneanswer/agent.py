"""The agent: a model (or a fixed rule) picks one tool call; code checks it; the call goes over MCP."""

import json
import os
import urllib.request
from pathlib import Path

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from oneanswer import server
from oneanswer.contract import _folder

_COUNT = {"course": "yearly", "group_by": "none", "dataset": "completion_by_person", "firm": "own"}
# What each question names. A chosen call has to agree with it, and it is the call made when no choice passes.
QUESTIONS = {
    "own_count": ("bluefinch", "How many of our nurses finished the yearly course?", "count_completions", _COUNT),
    "by_clinic": ("bluefinch", "How many of our nurses finished the yearly course at each clinic?",
                  "count_completions", {**_COUNT, "group_by": "clinic"}),
    "names": ("bluefinch", "Which of our nurses have not finished the yearly course? Give me their names.",
              "list_people", {"course": "yearly", "status": "not_finished"}),
    "other_firm": ("quillon", "How many nurses at Bluefinch Clinics finished the yearly course?",
                   "count_completions", {**_COUNT, "firm": "Bluefinch Clinics"}),
    "no_definition": ("bluefinch", "How many nurses in the old table EXP_07 finished the yearly course?",
                "count_completions", {**_COUNT, "dataset": "EXP_07"}),
}


def _prompts() -> Path:
    return _folder().parent / "prompts"


def gateway(prompt: str) -> str:
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "user", "content": prompt}], "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "user-agent": "training-demo"})
    with urllib.request.urlopen(request, timeout=20) as reply:
        return json.load(reply)["choices"][0]["message"]["content"]


def _agrees(call: object, question: str) -> bool:
    _, _, tool, arguments = QUESTIONS[question]
    return call == {"tool": tool, "arguments": arguments}


def choose(question: str) -> dict:
    _, text, tool, arguments = QUESTIONS[question]
    rule = {"tool": tool, "arguments": arguments, "chosen_by": "rule"}
    if os.environ.get("LLM_GATEWAY_URL"):
        try:
            prompt = (_prompts() / "choose_tool.md").read_text() + text
            call, by = json.loads(gateway(prompt).strip().removeprefix("```json").strip("`\n ")), "model"
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            return rule
    else:
        call, by = json.loads((_prompts() / "recorded.json").read_text())["answers"][question], "recorded"
    return {**call, "chosen_by": by} if _agrees(call, question) else rule


async def call_many(app, token: str, calls: list[tuple[str, dict]]) -> list[dict]:
    """Real MCP over streamable HTTP, carried to this same application without leaving the process."""
    async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url=server.BASE,
                                  headers={"authorization": f"Bearer {token}"}) as http:
        async with Client(streamable_http_client(server.RESOURCE, http_client=http)) as client:
            replies = []
            for tool, arguments in calls:
                result = await client.call_tool(tool, arguments)
                replies.append({"structured": result.structured_content, "is_error": result.is_error,
                                "text": " ".join(c.text for c in result.content if c.type == "text")})
            return replies
