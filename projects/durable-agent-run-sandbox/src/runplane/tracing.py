import json
import os

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

KEEP = ("gen_ai.", "logfire.msg", "runplane.", "tool_response", "tool_arguments")


class StoreExporter(SpanExporter):
    def __init__(self, store, run_id: str):
        self.store, self.run_id = store, run_id

    def export(self, spans):
        with self.store.tx() as q:
            for s in spans:
                attrs = {k: str(v)[:600] for k, v in (s.attributes or {}).items() if k.startswith(KEEP)}
                q("INSERT INTO spans VALUES (?,?,?,?,?,?,?)",
                  (self.run_id, format(s.context.span_id, "016x"),
                   format(s.parent.span_id, "016x") if s.parent else "", s.name,
                   s.start_time, s.end_time, json.dumps(attrs)))
        return SpanExportResult.SUCCESS


def provider(store, run_id: str) -> TracerProvider:
    """One provider per run. Setting OTEL_EXPORTER_OTLP_ENDPOINT needs the OTLP exporter installed."""
    p = TracerProvider()
    p.add_span_processor(SimpleSpanProcessor(StoreExporter(store, run_id)))
    if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        p.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter()))
    return p
