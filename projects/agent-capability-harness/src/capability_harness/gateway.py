"""Live model through a shared OpenAI-compatible gateway. It has no native tool calling, so tools go as JSON text."""

import json
import os
import re
import time
import urllib.error
import urllib.request

from pydantic_ai.messages import (
    ModelMessage,
    ModelResponse,
    RetryPromptPart,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)

from .capabilities import REJECTED


class GatewayError(RuntimeError):
    pass


BUSY_ATTEMPTS = 5


def _error_body(exc: urllib.error.HTTPError) -> dict:
    try:
        error = json.loads(exc.read())["error"]
    except (ValueError, KeyError, TypeError, OSError):
        return {}
    return error if isinstance(error, dict) else {}


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 200) -> tuple[str, str, str]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise GatewayError("no LLM_GATEWAY_URL configured")
    request = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    for attempt in range(1, BUSY_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                data = json.loads(response.read())
            break
        except urllib.error.HTTPError as exc:
            error = _error_body(exc)
            if exc.code == 429 and error.get("retryable") and attempt < BUSY_ATTEMPTS:
                time.sleep(min(float(error.get("retry_after", 10)), 15))
                continue
            reason = error.get("message") or f"HTTP {exc.code}"
            raise GatewayError(f"model gateway: {reason}") from exc
        except OSError as exc:
            raise GatewayError(f"model gateway unreachable: {exc}") from exc
    return data["choices"][0]["message"]["content"], data.get("x_tier", "unknown"), data.get("x_label", "")


SYSTEM = (
    "You are an agent working in a file workspace. Reply with ONE JSON object and nothing else.\n"
    'To use a tool: {"tool": "<name>", "args": {...}}. When finished: {"final": "<short summary>"}.\n'
    "Tools: list_files(); read_file(path, contains); write_file(path, content); delete_file(path); run_check(name).\n"
    "Make the change with the tools before you check it or say you are finished."
)


def transcript(messages: list[ModelMessage]) -> str:
    lines = []
    for message in messages:
        for part in message.parts:
            if isinstance(part, UserPromptPart):
                lines.append(f"{'HARNESS' if REJECTED in str(part.content) else 'TASK'}: {part.content}")
            elif isinstance(part, ToolCallPart):
                lines.append(f"YOU CALLED: {part.tool_name} {part.args_as_json_str()}")
            elif isinstance(part, ToolReturnPart):
                lines.append(f"RESULT: {part.content}")
            elif isinstance(part, RetryPromptPart):
                lines.append(f"HARNESS: {part.model_response()}")
            elif isinstance(part, TextPart):
                lines.append(f"YOU SAID: {part.content}")
    return "\n".join(lines) + "\nYour next JSON object:"


TOOL_NAMES = ("list_files", "read_file", "write_file", "delete_file", "run_check")


def parse(text: str) -> ModelResponse:
    match = re.search(r"\{.*", text, re.S)
    if match:
        try:
            obj, _ = json.JSONDecoder(strict=False).raw_decode(match.group())
        except ValueError:
            obj = None
        if isinstance(obj, dict):
            if "final" in obj:
                return ModelResponse(parts=[TextPart(str(obj["final"]))])
            args = obj.get("args", {})
            if obj.get("tool") in TOOL_NAMES and isinstance(args, dict):
                return ModelResponse(parts=[ToolCallPart(obj["tool"], args)])
    raise GatewayError(f"model reply was not a tool call or final answer: {text[:160]!r}")
