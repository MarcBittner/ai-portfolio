"""OpenTelemetry setup: a private TracerProvider with a bounded in-process exporter,
and an OTLP/JSON encoder (the wire shape of an OTLP/HTTP JSON export)."""

import threading
from collections import OrderedDict
from collections.abc import Sequence

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)

MAX_TRACES = 200
SERVICE = "llm-trace-demo"


class RingExporter(SpanExporter):
    """Keeps finished spans grouped by trace id; evicts the oldest trace past the cap."""

    def __init__(self, max_traces: int = MAX_TRACES) -> None:
        self.max_traces = max_traces
        self._lock = threading.Lock()
        self._traces: OrderedDict[int, list[ReadableSpan]] = OrderedDict()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        with self._lock:
            for s in spans:
                self._traces.setdefault(s.context.trace_id, []).append(s)
            while len(self._traces) > self.max_traces:
                self._traces.popitem(last=False)
        return SpanExportResult.SUCCESS

    def traces(self) -> list[tuple[int, list[ReadableSpan]]]:
        with self._lock:
            return [(k, list(v)) for k, v in self._traces.items()]

    def get(self, trace_id: int) -> list[ReadableSpan] | None:
        with self._lock:
            v = self._traces.get(trace_id)
            return list(v) if v is not None else None

    def clear(self) -> None:
        with self._lock:
            self._traces.clear()

    def shutdown(self) -> None:
        pass


EXPORTER = RingExporter()
PROVIDER = TracerProvider(resource=Resource.create({"service.name": SERVICE}))
PROVIDER.add_span_processor(SimpleSpanProcessor(EXPORTER))
TRACER = PROVIDER.get_tracer("llmtrace", "0.1.0")


def _any_value(v: object) -> dict:
    if isinstance(v, bool):
        return {"boolValue": v}
    if isinstance(v, int):
        return {"intValue": str(v)}
    if isinstance(v, float):
        return {"doubleValue": v}
    if isinstance(v, (list, tuple)):
        return {"arrayValue": {"values": [_any_value(x) for x in v]}}
    return {"stringValue": str(v)}


def _attrs(d: dict | None) -> list[dict]:
    return [{"key": k, "value": _any_value(v)} for k, v in (d or {}).items()]


def otlp_json(traces: list[list[ReadableSpan]]) -> dict:
    spans = []
    for group in traces:
        for s in group:
            ctx, parent = s.context, s.parent
            spans.append({
                "traceId": format(ctx.trace_id, "032x"),
                "spanId": format(ctx.span_id, "016x"),
                **({"parentSpanId": format(parent.span_id, "016x")} if parent else {}),
                "name": s.name,
                "kind": 1,
                "startTimeUnixNano": str(s.start_time),
                "endTimeUnixNano": str(s.end_time),
                "attributes": _attrs(dict(s.attributes or {})),
                "status": {"code": 1 if s.status.is_ok or s.status.is_unset else 2},
            })
    return {"resourceSpans": [{
        "resource": {"attributes": _attrs({"service.name": SERVICE})},
        "scopeSpans": [{"scope": {"name": "llmtrace", "version": "0.1.0"},
                        "spans": spans}],
    }]}
