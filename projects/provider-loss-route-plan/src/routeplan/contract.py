"""Reads one recorded streaming answer the way a client does, and says what may be routed to its sender.

The wire format is the common chat completions stream: `data: {json}` lines and a closing `data: [DONE]`."""
import json

from pydantic import BaseModel, Field

COUNT_SLACK = 0.02  # two tokenizers rarely agree to the token


class Tool(BaseModel):
    name: str = Field(max_length=80)
    required: list[str] = Field(max_length=20)


class Sent(BaseModel):
    """What the gateway knows about the request it recorded."""
    prompt_tokens: int = Field(ge=1, le=10_000_000)
    repeated_tokens: int = Field(0, ge=0, le=10_000_000)
    tool: Tool


class Recording(BaseModel):
    sent: Sent
    stream: str = Field(max_length=60_000)


def _shaped(chunk) -> bool:
    """Whether a client could walk through this line without tripping."""
    def sound(value, kind):
        return value is None or isinstance(value, kind)

    if not isinstance(chunk, dict) or not sound(chunk.get("choices"), list) or not sound(chunk.get("id"), str):
        return False
    for choice in chunk.get("choices") or []:
        if not isinstance(choice, dict) or not sound(choice.get("finish_reason"), str) or not sound(choice.get("delta"), dict):
            return False
        pieces = (choice.get("delta") or {}).get("tool_calls")
        if not sound(pieces, list):
            return False
        for piece in pieces or []:
            part = piece.get("function") if isinstance(piece, dict) else 0
            if not sound(part, dict) or not sound(piece.get("index"), int):
                return False
            if part and not (sound(part.get("name"), str) and sound(part.get("arguments"), str)):
                return False
    return True


def _calls(chunks) -> tuple[dict, str | None]:
    """Puts the tool call together from its pieces, by index, as client libraries do."""
    calls, fault = {}, None
    for at, chunk in chunks:
        for choice in chunk.get("choices") or []:
            for piece in (choice.get("delta") or {}).get("tool_calls") or []:
                index = piece.get("index")
                if index is None:
                    fault = fault or f"line {at}: a piece of the tool call has no index, so a client cannot place it"
                    index = max(calls, default=0)
                call = calls.setdefault(index, {"name": "", "arguments": ""})
                part = piece.get("function") or {}
                call["name"] += part.get("name") or ""
                call["arguments"] += part.get("arguments") or ""
    return calls, fault


def check(rec: Recording) -> dict:
    findings, chunks, done, broken = [], [], False, None
    for at, raw in enumerate(rec.stream.splitlines(), 1):
        text = raw.strip()
        if not text or text.startswith((":", "event:", "id:", "retry:")):
            continue
        if not text.startswith("data:"):
            broken = broken or f"line {at} does not start with “data:”"
            continue
        body = text[5:].strip()
        if body == "[DONE]":
            done = True
            continue
        try:
            chunk = json.loads(body)
        except (ValueError, RecursionError):
            chunk = None
        if not _shaped(chunk):
            broken = broken or f"line {at} is not a JSON object of the expected shape"
            continue
        if chunk.get("error"):
            broken = broken or f"line {at} carries an error in the middle of the answer"
        chunks.append((at, chunk))

    def add(name, ok, good, bad, effect):
        findings.append({"name": name, "ok": ok, "text": good if ok else bad, "effect": None if ok else effect})

    reasons = [c.get("finish_reason") for _, k in chunks for c in k.get("choices") or [] if c.get("finish_reason")]
    if not broken and not done:
        broken = "the closing [DONE] line is missing"
    if not broken and len(reasons) != 1:
        broken = f"there are {len(reasons)} finish reasons, a client expects one"
    add("Stream", not broken, "Every line can be read, and it ends once.", f"{broken[:1].upper()}{broken[1:]}." if broken else "", "no traffic")
    ids = {k.get("id") for _, k in chunks}
    traced = len(ids) == 1 and None not in ids and "" not in ids
    add("Request ID", traced, "One ID on every line.", "The ID is missing or changes, so a failed answer cannot be traced.", "note only")

    calls, fault = _calls(chunks)
    tool = rec.sent.tool
    if not fault:
        call = next((c for c in calls.values() if c["name"] == tool.name), None)
        if not call:
            named = ", ".join(c["name"][:40] or "no name" for c in calls.values())
            fault = f"the request asked for {tool.name}, the answer calls {named or 'no tool'}"
        else:
            try:
                got = json.loads(call["arguments"])
                missing = [k for k in tool.required if not isinstance(got, dict) or k not in got]
                if missing:
                    fault = f"the arguments lack {', '.join(missing)}"
            except (ValueError, RecursionError):
                fault = f"the arguments do not parse once put together: {call['arguments'][:60]}"
        if not fault and reasons != ["tool_calls"]:
            fault = f"the finish reason is “{reasons[0] if reasons else 'missing'}”, so a client never runs the tool"
    add("Tool call", not fault, f"{tool.name} arrives whole, with {', '.join(tool.required) or 'no arguments needed'}.",
        f"{fault[:1].upper()}{fault[1:]}." if fault else "", "no tool traffic")

    usage = next((k["usage"] for _, k in reversed(chunks) if isinstance(k.get("usage"), dict)), None)
    prompt = usage.get("prompt_tokens") if usage else None
    over, cache = 1.0, True
    if not isinstance(prompt, int) or isinstance(prompt, bool) or prompt < 0:
        add("Token count", False, "", "No usage numbers, so its bill cannot be checked.", "note only")
        cache = False
    else:
        ratio = prompt / rec.sent.prompt_tokens
        over = max(1.0, ratio) if abs(ratio - 1) > COUNT_SLACK else 1.0
        add("Token count", over == 1.0, f"{prompt:,} input tokens billed, {rec.sent.prompt_tokens:,} sent.",
            f"{prompt:,} input tokens billed, {rec.sent.prompt_tokens:,} sent: {100 * (ratio - 1):.0f}% more.", "dearer input")
        details = usage.get("prompt_tokens_details")
        cached = details.get("cached_tokens") if isinstance(details, dict) else 0
        cached = cached if isinstance(cached, int) else 0
        cache = rec.sent.repeated_tokens == 0 or cached >= rec.sent.repeated_tokens / 2
        add("Cache price", cache, f"{cached:,} of {rec.sent.repeated_tokens:,} repeated tokens billed at the cache price.",
            f"{cached:,} of {rec.sent.repeated_tokens:,} repeated tokens billed at the cache price.", "no cache price")
    return {"chat": not broken, "tools": not broken and not fault, "over": round(over, 4), "cache": cache, "findings": findings}
