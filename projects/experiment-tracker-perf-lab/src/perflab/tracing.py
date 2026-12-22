"""One traced request through the service, recorded with the OpenTelemetry SDK into memory."""

import time
from contextlib import contextmanager

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from . import store

clock = time.time_ns
REQUESTS = 5


@contextmanager
def _span(tracer, name):
    with tracer.start_as_current_span(name, start_time=clock(), end_on_exit=False) as sp:
        yield sp
        sp.end(end_time=clock())


def trace_op(variant: str, kind: str = "read", run_id: int = 3, metric: str = "loss") -> dict:
    """The median of several requests by total time, so one stall cannot name the dominant span."""
    s = store.build(variant)
    traces = [_trace_once(s, kind, run_id, metric) for _ in range(REQUESTS)]
    traces.sort(key=lambda t: t["total_ms"])
    return {"variant": variant, **traces[REQUESTS // 2]}


def _trace_once(s: store.Store, kind: str, run_id: int, metric: str) -> dict:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("perflab")
    root_name = "GET /runs/{id}/series" if kind == "read" else "POST /runs/{id}/log"
    with _span(tracer, root_name) as root:
        root.set_attribute("run.id", run_id)
        with _span(tracer, "auth.check"):
            pass
        if kind == "read":
            with _span(tracer, "db.query") as q:
                q.set_attribute("db.system", "sqlite")
                q.set_attribute(
                    "db.statement", "SELECT step, value FROM points WHERE run_id=? AND metric=?"
                )
                rows = s.read_series(run_id, metric)
            with _span(tracer, "serialize") as ser:
                ser.set_attribute("rows", len(rows))
                ser.set_attribute("bytes", len(",".join(f"[{a},{b}]" for a, b in rows)))
        else:
            with _span(tracer, "db.write") as w:
                w.set_attribute("db.system", "sqlite")
                w.set_attribute("points", 20)
                s.log_batch(run_id, metric, store.STEPS + 5, [0.5] * 20)
    provider.shutdown()
    spans = exporter.get_finished_spans()
    total = next(sp for sp in spans if sp.parent is None)
    total_ms = (total.end_time - total.start_time) / 1e6
    out = []
    for sp in spans:
        ms = (sp.end_time - sp.start_time) / 1e6
        out.append(
            {
                "name": sp.name,
                "trace_id": format(sp.context.trace_id, "032x"),
                "span_id": format(sp.context.span_id, "016x"),
                "parent_id": format(sp.parent.span_id, "016x") if sp.parent else None,
                "ms": round(ms, 3),
                "share_pct": round(100 * ms / total_ms, 1) if total_ms else 0.0,
                "attributes": dict(sp.attributes or {}),
            }
        )
    child = [o for o in out if o["parent_id"]]
    top = max(child, key=lambda o: o["ms"])
    return {
        "total_ms": round(total_ms, 3),
        "spans": out,
        "dominant": top["name"],
    }
