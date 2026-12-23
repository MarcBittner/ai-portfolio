from contextlib import contextmanager

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter


class Tracer:
    def __init__(self):
        self.exporter = InMemorySpanExporter()
        provider = TracerProvider(shutdown_on_exit=False)
        provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.tracer = provider.get_tracer("vendorpipe")

    def rows(self, last: int = 60) -> list[dict]:
        out = []
        spans = self.exporter.get_finished_spans()
        if len(spans) > 4 * last:
            self.exporter.clear()
        for s in spans[-last:]:
            out.append({"name": s.name, "ms": round((s.end_time - s.start_time) / 1e6, 1),
                        "attributes": dict(s.attributes or {})})
        return out


@contextmanager
def span(tracer: Tracer, name: str, **attributes):
    with tracer.tracer.start_as_current_span(name, attributes=attributes) as s:
        yield s
