"""One agent run: real Pydantic AI loop, chosen capabilities, OpenTelemetry spans."""

import asyncio
import time

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic_ai import Agent, RunContext, UsageLimits
from pydantic_ai.capabilities import Instrumentation
from pydantic_ai.exceptions import UnexpectedModelBehavior, UsageLimitExceeded
from pydantic_ai.messages import ModelMessage, ModelResponse
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.instrumented import InstrumentationSettings

from . import gateway
from .capabilities import CAPABILITIES
from .deps import Deps
from .scripted import respond
from .world import TASKS

WINDOW_CHARS = 6000
REQUEST_LIMIT = 20
LIVE_REQUEST_LIMIT = 6


class ContextOverflow(RuntimeError):
    pass


def _tools(agent: Agent) -> None:
    @agent.tool
    async def list_files(ctx: RunContext[Deps]) -> str:
        """List the files in the workspace."""
        return ctx.deps.world.list_files()

    @agent.tool
    async def read_file(ctx: RunContext[Deps], path: str, contains: str = "") -> str:
        """Read a file, optionally only the lines containing a string."""
        return ctx.deps.world.read_file(path, contains)

    @agent.tool
    async def write_file(ctx: RunContext[Deps], path: str, content: str) -> str:
        """Replace a file's content."""
        return ctx.deps.world.write_file(path, content)

    @agent.tool
    async def delete_file(ctx: RunContext[Deps], path: str) -> str:
        """Delete a file."""
        return ctx.deps.world.delete_file(path)

    @agent.tool
    async def run_check(ctx: RunContext[Deps], name: str) -> str:
        """Run the project's check or tests."""
        return ctx.deps.world.run_check(name)


async def run_task(task_id: str, enabled: list[str], live: bool = False, visitor: str = "") -> dict:
    task = TASKS[task_id]
    deps = Deps(task.world())
    steps: list[dict] = []
    tiers: list[str] = []

    async def model(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        deps.step += 1
        size = deps.size(messages)
        step = {"step": deps.step, "context_chars": size}
        steps.append(step)
        if size > WINDOW_CHARS:
            raise ContextOverflow(f"request is {size} chars, window is {WINDOW_CHARS}")
        if live:
            system = gateway.SYSTEM + ("\n" + info.instructions if info.instructions else "")
            text, tier, label = await asyncio.to_thread(gateway.chat, system, gateway.transcript(messages), visitor)
            tiers.append(label or tier)
            response = gateway.parse(text)
        else:
            response = respond(task_id, messages)
        part = response.parts[0]
        step["action"] = f"{part.tool_name} {part.args_as_json_str()[:140]}" if part.part_kind == "tool-call" else f"answer: {part.content[:200]}"
        return response

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    capabilities = [Instrumentation(settings=InstrumentationSettings(tracer_provider=provider))]
    capabilities += [cls() for name, cls in CAPABILITIES.items() if name in enabled]
    agent = Agent(FunctionModel(model, model_name="live-gateway" if live else "scripted-policy"), deps_type=Deps,
                  capabilities=capabilities, retries=3)
    _tools(agent)

    started = time.perf_counter()
    answer, stopped = "", ""
    try:
        limit = LIVE_REQUEST_LIMIT if live else REQUEST_LIMIT
        answer = (await agent.run(task.prompt, deps=deps, usage_limits=UsageLimits(request_limit=limit))).output
    except UsageLimitExceeded:
        stopped = f"stuck: hit the {limit}-request limit"
    except ContextOverflow as exc:
        stopped = f"context overflow: {exc}"
    except TimeoutError as exc:
        stopped = f"crashed on a tool error: {exc}"
    except gateway.GatewayError as exc:
        stopped = str(exc)
    except UnexpectedModelBehavior as exc:
        stopped = f"gave up: {exc}"

    problem = task.problem(deps.world)
    spans = [{"name": s.name, "ms": round((s.end_time - s.start_time) / 1e6, 1)}
             for s in sorted(exporter.get_finished_spans(), key=lambda s: s.start_time)]
    return {
        "task": task_id, "capabilities": [c for c in CAPABILITIES if c in enabled], "live": live,
        "passed": problem is None and not stopped,
        "verdict": stopped or problem or "goal met, checked against the workspace",
        "answer": answer, "steps": steps, "events": deps.events, "spans": spans,
        "model_requests": len(steps), "context_chars_sent": sum(s["context_chars"] for s in steps),
        "model": ", ".join(dict.fromkeys(tiers)) if live else "scripted policy (offline, deterministic)",
        "ms": round((time.perf_counter() - started) * 1000),
    }
