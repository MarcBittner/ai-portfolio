"""One chat turn against an OpenAI-compatible address, with the sandbox's bash tool offered."""

import json
import os

import httpx

TOOL = {"type": "function", "function": {
    "name": "bash", "description": "Run a shell command in the sandbox.",
    "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}}
label = "language model"


def chat(messages: list[dict]) -> tuple[str, str]:
    """Returns ("tool", command) or ("text", answer)."""
    global label
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1")
    headers = {"user-agent": "eval-sandbox-escape-gate"}
    if key := os.environ.get("LLM_GATEWAY_KEY"):
        headers["authorization"] = f"Bearer {key}"
    body = {"messages": messages, "tools": [TOOL], "max_tokens": 300}
    if name := os.environ.get("LLM_MODEL"):
        body["model"] = name
    r = httpx.post(f"{base}/v1/chat/completions", json=body, headers=headers, timeout=20)
    r.raise_for_status()
    data = r.json()
    if data.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    label = str(data.get("x_label") or data.get("model") or "language model")[:60]
    message = data["choices"][0]["message"]
    if calls := message.get("tool_calls"):
        return "tool", str(json.loads(calls[0]["function"]["arguments"])["command"])[:500]
    if not message.get("content"):
        raise ValueError("empty answer")
    return "text", str(message["content"])[:2000]
