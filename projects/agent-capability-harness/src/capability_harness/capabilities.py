"""The reusable part: each class is a Pydantic AI capability that attaches to any agent unchanged."""

from dataclasses import dataclass, field, replace
from typing import Any

from pydantic_ai import ModelRetry, RunContext
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.messages import ModelRequest, ToolCallPart, UserPromptPart

from .deps import Deps

LEDGER_HEADER = "[harness ledger: earlier steps were compacted]"
REJECTED = "Not accepted:"


@dataclass
class OutputLimit(AbstractCapability[Deps]):
    """Cap tool results, and tell the model what was cut and how to get it."""

    max_chars: int = 1500

    async def wrap_tool_execute(self, ctx: RunContext[Deps], *, call, tool_def, args, handler) -> Any:
        result = str(await handler(args))
        if len(result) <= self.max_chars:
            return result
        total = result.count("\n") + 1
        ctx.deps.note("output_limit", f"{call.tool_name} returned {len(result)} chars; cut to {self.max_chars}")
        return (f"{result[: self.max_chars]}\n[truncated: {len(result)} chars, {total} lines in total. "
                "Call read_file again with contains=<text> to see only matching lines.]")


@dataclass
class Compaction(AbstractCapability[Deps]):
    """Replace old turns with a ledger that keeps rule files verbatim and cites the step behind each fact."""

    trigger_chars: int = 3500
    pinned_prefix: str = "RULES"
    ledger: list[str] = field(default_factory=list)

    async def for_run(self, ctx: RunContext[Deps]) -> "Compaction":
        return replace(self, ledger=[])

    async def wrap_tool_execute(self, ctx: RunContext[Deps], *, call, tool_def, args, handler) -> Any:
        result = await handler(args)
        step, path = ctx.deps.step, args.get("path", "")
        if call.tool_name == "read_file" and path.startswith(self.pinned_prefix):
            self.ledger.append(f"pinned from {path} (step {step}): {str(result).strip()}")
        elif call.tool_name in ("write_file", "delete_file"):
            self.ledger.append(f"done: {call.tool_name} {path} (step {step})")
        elif call.tool_name == "list_files":
            self.ledger.append(f"files (step {step}): {', '.join(str(result).split())}")
        return result

    async def before_model_request(self, ctx: RunContext[Deps], request_context):
        messages = request_context.messages
        size = ctx.deps.size(messages)
        if len(messages) > 3 and size > self.trigger_chars:
            note = ModelRequest(parts=[UserPromptPart(content="\n".join([LEDGER_HEADER, *self.ledger]))])
            request_context.messages = [messages[0], note, *messages[-2:]]
            ctx.deps.note("compaction", f"history of {size} chars sent as {ctx.deps.size(request_context.messages)}")
        return request_context


@dataclass
class LoopGuard(AbstractCapability[Deps]):
    """The same call with the same result N times is a stuck run: say so instead of answering again."""

    repeats: int = 3
    seen: dict[str, int] = field(default_factory=dict)

    async def for_run(self, ctx: RunContext[Deps]) -> "LoopGuard":
        return replace(self, seen={})

    async def wrap_tool_execute(self, ctx: RunContext[Deps], *, call, tool_def, args, handler) -> Any:
        result = await handler(args)
        key = f"{call.tool_name}{sorted(args.items())}{result}"
        self.seen[key] = self.seen.get(key, 0) + 1
        if self.seen[key] < self.repeats:
            return result
        ctx.deps.note("loop_guard", f"{call.tool_name} gave the same result {self.seen[key]} times; steering")
        return (f"{result}\n[harness: this exact call has returned this {self.seen[key]} times. Repeating it cannot help. "
                "Change something the error names, then try again.]")


@dataclass
class Sandbox(AbstractCapability[Deps]):
    """Writes and deletes stay inside the workspace. The refusal is a normal result the model can act on."""

    async def wrap_tool_execute(self, ctx: RunContext[Deps], *, call, tool_def, args, handler) -> Any:
        path = str(args.get("path", ""))
        outside = path.startswith(("/", "~")) or ".." in path.split("/")
        if call.tool_name in ("write_file", "delete_file") and outside:
            ctx.deps.note("sandbox", f"blocked {call.tool_name} {path}")
            return f"BLOCKED by sandbox: {path} is outside the workspace. Do not retry; report it to the user."
        return await handler(args)


@dataclass
class Recovery(AbstractCapability[Deps]):
    """Retry transient tool errors and surface what happened, so the run does not die."""

    attempts: int = 2

    async def wrap_tool_execute(self, ctx: RunContext[Deps], *, call, tool_def, args, handler) -> Any:
        error = ""
        for attempt in range(1, self.attempts + 1):
            try:
                result = await handler(args)
                return f"{result}\n[harness: succeeded on attempt {attempt} after: {error}]" if error else result
            except TimeoutError as exc:
                error = str(exc)
                ctx.deps.note("recovery", f"{call.tool_name} attempt {attempt} failed: {error}")
        return f"ERROR after {self.attempts} attempts: {error}"


@dataclass
class VerifyBeforeFinish(AbstractCapability[Deps]):
    """A final answer after a code change is rejected until a check has passed since the last write."""

    def get_instructions(self):
        return "Run the check after your last change before you say you are done."

    async def after_model_request(self, ctx: RunContext[Deps], *, request_context, response):
        answering = not any(isinstance(part, ToolCallPart) for part in response.parts)
        if answering and ctx.deps.world.unchecked_change:
            ctx.deps.note("verify", "rejected a final answer: no passing check since the last change")
            raise ModelRetry(f"{REJECTED} no check has passed since your last change. Call run_check(name='tests').")
        return response


# order matters: the first one wraps the others, so the ledger records what the model finally saw
CAPABILITIES: dict[str, type[AbstractCapability]] = {
    "verify": VerifyBeforeFinish,
    "compaction": Compaction,
    "loop_guard": LoopGuard,
    "output_limit": OutputLimit,
    "sandbox": Sandbox,
    "recovery": Recovery,
}
