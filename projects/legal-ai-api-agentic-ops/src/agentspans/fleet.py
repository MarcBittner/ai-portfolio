"""A synthetic fleet of three agents over one hour. A fault, if any, starts at minute 30.
Spans are produced by the real OpenTelemetry SDK through ``instrument``."""
import random
from dataclasses import dataclass
from functools import lru_cache

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.id_generator import IdGenerator

from .instrument import agent_run

FAULT_MINUTE = 30
EPOCH_NS = 1_760_000_000 * 1_000_000_000

AGENTS = {
    "case-research": {"model": "large-model", "tools": ["caselaw.search", "statute.lookup", "memo.draft"]},
    "draft-review": {"model": "small-model", "tools": ["caselaw.search", "clause.extract", "redline.write"]},
    "citation-check": {"model": "large-model", "tools": ["citation.resolve", "quote.match"]},
}


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    story: str
    fault: str  # tool_timeouts | agent_loop | model_latency | none


SCENARIOS = [
    Scenario("tool-timeouts", "Legal research answers start failing", "The case-law search service ships a release half way through the hour.", "tool_timeouts"),
    Scenario("agent-loop", "The bill jumps, nothing errors", "A new prompt version goes out for the contract drafting agent.", "agent_loop"),
    Scenario("slow-model", "Citation checks get slow", "One model's response time climbs.", "model_latency"),
    Scenario("noise", "A short burst of errors", "A few random failures, the kind that should not wake anyone.", "none"),
]


class Clock:
    def __init__(self, start_ns: int):
        self.t = start_ns

    def now(self) -> int:
        return self.t

    def advance(self, ms: float) -> None:
        self.t += int(ms * 1_000_000)


class SeededIds(IdGenerator):
    def __init__(self, seed: str):
        self.r = random.Random("ids:" + seed)

    def generate_span_id(self) -> int:
        return self.r.getrandbits(64) or 1

    def generate_trace_id(self) -> int:
        return self.r.getrandbits(128) or 1


class Collect(SpanExporter):
    def __init__(self):
        self.spans = []

    def export(self, spans):
        self.spans.extend(spans)
        return SpanExportResult.SUCCESS


def generate(fault: str, seed: str, runs: int = 360, strength: float = 1.0) -> dict[str, list]:
    """Returns {trace_id_hex: [span dicts]}. ``strength`` scales how hard the fault hits."""
    rng = random.Random(seed)
    sink = Collect()
    provider = TracerProvider(id_generator=SeededIds(seed), shutdown_on_exit=False)
    provider.add_span_processor(SimpleSpanProcessor(sink))
    tracer = provider.get_tracer("agentspans", "0.1.0")
    names = list(AGENTS)
    for i in range(runs):
        minute = i * 60 // runs
        agent = names[i % len(names)]
        cfg = AGENTS[agent]
        live = minute >= FAULT_MINUTE
        looping = fault == "agent_loop" and live and agent == "draft-review"
        clock = Clock(EPOCH_NS + minute * 60_000_000_000 + rng.randrange(60_000) * 1_000_000)
        version = "v14" if looping else "v13"
        with agent_run(tracer, clock, agent, version, minute) as (run, outcome):
            _model_call(run, clock, rng, cfg["model"], fault, live, strength)
            for tool in cfg["tools"]:
                release = "2.4.0" if fault == "tool_timeouts" and live and tool == "caselaw.search" else "2.3.1"
                repeats = 1
                if looping and tool == "clause.extract":
                    repeats = 1 + int(rng.randint(5, 11) * strength)
                for _ in range(repeats):
                    ok = _tool_call(run, clock, rng, tool, release, strength)
                    if repeats > 1:
                        _model_call(run, clock, rng, cfg["model"], fault, live, strength)
                if not ok:
                    outcome["ok"] = False
                    break
            if outcome["ok"]:
                _model_call(run, clock, rng, cfg["model"], fault, live, strength)
            if fault == "none" and 41 <= minute <= 42 and rng.random() < 0.15:
                outcome["ok"] = False
    traces: dict[str, list] = {}
    for s in sink.spans:
        traces.setdefault(format(s.context.trace_id, "032x"), []).append({
            "span_id": format(s.context.span_id, "016x"),
            "parent_id": format(s.parent.span_id, "016x") if s.parent else None,
            "name": s.name, "start_ns": s.start_time, "end_ns": s.end_time,
            "ms": (s.end_time - s.start_time) / 1_000_000,
            "error": s.status.status_code.name == "ERROR", "attrs": dict(s.attributes or {})})
    for spans in traces.values():
        spans.sort(key=lambda x: (x["parent_id"] is not None, x["start_ns"]))
    return traces


def _model_call(run, clock, rng, model, fault, live, strength):
    with run.model(model) as span:
        ms = rng.uniform(500, 1100) if model == "large-model" else rng.uniform(200, 450)
        if fault == "model_latency" and live and model == "large-model":
            ms *= 1 + 4 * strength
        clock.advance(ms)
        span.usage(model, rng.randint(900, 1500), rng.randint(120, 300))


def _tool_call(run, clock, rng, tool, release, strength) -> bool:
    with run.tool(tool, release) as span:
        if release == "2.4.0" and rng.random() < 0.55 * strength:
            clock.advance(5000)
            span.fail("timeout")
            return False
        clock.advance(rng.uniform(40, 220))
        if rng.random() < 0.004:
            span.fail("upstream_5xx")
            return False
        return True


@lru_cache(maxsize=8)
def window(scenario_id: str) -> dict[str, list]:
    sc = scenario(scenario_id)
    return generate(sc.fault, sc.id)


def scenario(scenario_id: str) -> Scenario:
    for s in SCENARIOS:
        if s.id == scenario_id:
            return s
    raise KeyError(scenario_id)
