"""A real model behind an OpenAI-compatible address, with the same interface as the script.

For the command line only. The page never calls it.
"""

import json
import os
import urllib.request

from .standin import StandIn

MAX_RUNS = 20
KINDS = {"integer": "integer", "number": "number", "boolean": "boolean"}


def _tools(tools):
    return [{"type": "function", "function": {"name": t["name"], "parameters": {"type": "object", "properties": {
        name: {"type": KINDS.get(kind, "string")} for name, kind in t["parameters"].items()}}}} for t in tools]


def _messages(messages):
    out, calls = [], 0
    for m in messages:
        if m["role"] == "assistant" and "tool" in m:
            calls += 1
            out.append({"role": "assistant", "content": None, "tool_calls": [{
                "id": f"call{calls}", "type": "function",
                "function": {"name": m["tool"], "arguments": json.dumps(m["args"])}}]})
        elif m["role"] == "tool":
            out.append({"role": "tool", "tool_call_id": f"call{calls}", "content": m["content"]})
        else:
            out.append({"role": m["role"], "content": m["content"]})
    return out


class Gateway:
    def __init__(self, url, model, key=""):
        self.url, self.model, self.key = url.rstrip("/"), model, key
        self.name = f"the model at LLM_GATEWAY_URL ({model})"

    def complete(self, messages, tools, run):
        body = {"model": self.model, "messages": _messages(messages), "tools": _tools(tools)}
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        request = urllib.request.Request(f"{self.url}/chat/completions", json.dumps(body).encode(), headers)
        with urllib.request.urlopen(request, timeout=60) as response:
            message = json.load(response)["choices"][0]["message"]
        calls = message.get("tool_calls")
        if not calls:
            return {"text": str(message.get("content") or "")}
        function = calls[0]["function"]
        try:
            args = json.loads(function.get("arguments") or "{}")
        except ValueError:
            args = None  # the shop refuses a call it cannot read
        return {"tool": str(function["name"]), "args": args}


def from_environment(environ=os.environ):
    url = environ.get("LLM_GATEWAY_URL", "")
    if not url:
        return StandIn()
    return Gateway(url, environ.get("LLM_MODEL", "default"), environ.get("LLM_GATEWAY_KEY", ""))
