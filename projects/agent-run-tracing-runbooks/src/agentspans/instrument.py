"""The instrumentation API a product engineer would call. Attribute names follow the
OpenTelemetry GenAI semantic conventions; anything outside them is under ``app.``."""
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

# Illustrative prices, USD per million tokens (input, output).
PRICES = {"large-model": (3.0, 15.0), "small-model": (0.25, 1.25)}


def cost_usd(model: str, tokens_in: int, tokens_out: int) -> float:
    pin, pout = PRICES[model]
    return (tokens_in * pin + tokens_out * pout) / 1_000_000


class Span:
    def __init__(self, run: "AgentRun", span):
        self.run, self.span = run, span

    def usage(self, model: str, tokens_in: int, tokens_out: int) -> None:
        usd = cost_usd(model, tokens_in, tokens_out)
        self.span.set_attributes({"gen_ai.usage.input_tokens": tokens_in,
                                  "gen_ai.usage.output_tokens": tokens_out, "app.cost_usd": usd})
        self.run.cost += usd

    def fail(self, error_type: str) -> None:
        self.span.set_attribute("error.type", error_type)
        self.span.set_status(Status(StatusCode.ERROR, error_type))


class AgentRun:
    def __init__(self, tracer, clock, context):
        self.tracer, self.clock, self.context = tracer, clock, context
        self.cost = 0.0
        self.tool_calls = 0

    @contextmanager
    def _child(self, name: str, attrs: dict):
        span = self.tracer.start_span(name, context=self.context, attributes=attrs, start_time=self.clock.now())
        try:
            yield Span(self, span)
        finally:
            span.end(end_time=self.clock.now())

    def model(self, model: str):
        return self._child(f"chat {model}", {"gen_ai.operation.name": "chat", "gen_ai.request.model": model})

    def tool(self, tool: str, server_version: str):
        self.tool_calls += 1
        return self._child(f"execute_tool {tool}", {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": tool,
                                                    "app.tool.server_version": server_version})


@contextmanager
def agent_run(tracer, clock, agent: str, prompt_version: str, minute: int):
    root = tracer.start_span(f"invoke_agent {agent}", start_time=clock.now(), attributes={
        "gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": agent,
        "app.prompt_version": prompt_version, "app.minute": minute})
    run = AgentRun(tracer, clock, trace.set_span_in_context(root))
    outcome = {"ok": True}
    try:
        yield run, outcome
    finally:
        root.set_attributes({"app.cost_usd": run.cost, "app.tool_calls": run.tool_calls})
        if not outcome["ok"]:
            root.set_status(Status(StatusCode.ERROR, "run failed"))
        root.end(end_time=clock.now())
