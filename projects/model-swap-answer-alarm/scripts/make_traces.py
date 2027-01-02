"""Runs the made-up assistant through the OpenTelemetry SDK and saves its traces as OTLP/JSON lines."""

import base64
import gzip
import json
import math

from google.protobuf.json_format import MessageToDict
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.common.trace_encoder import encode_spans
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.id_generator import IdGenerator
from opentelemetry.trace import NonRecordingSpan, SpanContext, SpanKind, TraceFlags

from make_key import DATA
from papers import SCENARIOS
from world import CHANGE_HOUR, checks, rng, shown_day

DAY_START = 1_773_122_400 * 10**9  # Tuesday 10 March 2026, 06:00 UTC
SECOND = 10**9


class Seeded(IdGenerator):
    """The same ids every time the file is made."""

    def __init__(self):
        self.r = rng("ids")

    def generate_trace_id(self):
        return self.r.getrandbits(128) or 1

    def generate_span_id(self):
        return self.r.getrandbits(64) or 1


def as_otlp_json(spans):
    message = MessageToDict(encode_spans(spans), use_integers_for_enums=True)
    for resource in message["resourceSpans"]:
        for scope in resource["scopeSpans"]:
            for span in scope["spans"]:
                # OTLP/JSON writes ids as hex where protobuf JSON would write base64.
                for key in ("traceId", "spanId", "parentSpanId"):
                    if key in span:
                        span[key] = base64.b64decode(span[key]).hex()
    return json.dumps(message, separators=(",", ":"))


def model_call(tracer, context, model, row, scene, start, r):
    question, title, paper, right, wrong_text, reason = scene
    new = model == "new-model"
    wrong = row["wrong_new" if new else "wrong_old"]
    verdict_wrong = row["scored_wrong_new" if new else "scored_wrong_old"]
    error = "503" if r.random() < 0.003 else None
    cut = not error and r.random() < (0.004 if new else 0.002)
    seconds = math.exp(r.gauss(math.log(1.4 if new else 1.9), 0.25))
    tokens_in = round(r.gauss(1400, 90))
    tokens_out = 400 if cut else max(40, round(r.gauss(150 if new else 185, 22)))
    attributes = {
        "gen_ai.operation.name": "chat",
        "gen_ai.provider.name": "example",
        "gen_ai.request.model": model,
    }
    span = tracer.start_span(f"chat {model}", context=context, kind=SpanKind.CLIENT, attributes=attributes, start_time=start)
    end = start + int(seconds * SECOND)
    if error:
        span.set_attribute("error.type", error)
    else:
        answer = wrong_text if wrong else right
        span.set_attributes({
            "gen_ai.response.model": model,
            "gen_ai.usage.input_tokens": tokens_in,
            "gen_ai.usage.output_tokens": tokens_out,
            "gen_ai.response.finish_reasons": ["length" if cut else "stop"],
            "support.answer.text": answer[: len(answer) // 2] if cut else answer,
        })
        event = {"gen_ai.evaluation.name": "matches the store papers"}
        if row["timeout"]:
            event["error.type"] = "timeout"
        else:
            if not verdict_wrong:
                why = "The answer matches the paper."
            elif wrong:
                why = reason
            else:
                why = "The scorer found the answer does not match the paper."
            event |= {
                "gen_ai.evaluation.score.value": 0.0 if verdict_wrong else 1.0,
                "gen_ai.evaluation.score.label": "fail" if verdict_wrong else "pass",
                "gen_ai.evaluation.explanation": why,
                "support.scorer.input_tokens": round(r.gauss(1500, 80)),
                "support.scorer.output_tokens": round(r.gauss(60, 8)),
            }
        span.add_event("gen_ai.evaluation.result", event, timestamp=end + SECOND)
    span.end(end_time=end)
    return end


def main():
    memory = InMemorySpanExporter()
    provider = TracerProvider(resource=Resource({"service.name": "support-assistant"}), id_generator=Seeded())
    provider.add_span_processor(SimpleSpanProcessor(memory))
    tracer = provider.get_tracer("support-assistant")
    served, old, truth = [], [], {"new": [], "old": []}
    hourly = dict(checks(1))
    for row in shown_day():
        r = rng("trace", row["i"])
        if row["t"] % 3600 == 0:
            with tracer.start_as_current_span("scorer check", start_time=DAY_START + row["t"] * SECOND,
                                              end_on_exit=False) as span:
                for item, moved in enumerate(hourly[row["t"]]):
                    known = "fail" if item % 4 == 0 else "pass"
                    label = ("pass" if known == "fail" else "fail") if moved else known
                    span.add_event("gen_ai.evaluation.result", {
                        "gen_ai.evaluation.name": "matches the store papers",
                        "gen_ai.evaluation.score.label": label,
                        "support.check.item": item,
                        "support.check.known_label": known,
                        "support.scorer.input_tokens": round(rng("ct", row["i"], item).gauss(1500, 80)),
                        "support.scorer.output_tokens": round(rng("co", row["i"], item).gauss(60, 8)),
                    }, timestamp=DAY_START + row["t"] * SECOND)
                span.end(end_time=DAY_START + (row["t"] + 60) * SECOND)
            served.append(as_otlp_json(memory.get_finished_spans()))
            memory.clear()
        scene = SCENARIOS[row["kind"]][r.randrange(len(SCENARIOS[row["kind"]]))]
        start = DAY_START + row["t"] * SECOND + r.randrange(SECOND * 10)
        root = tracer.start_span("support.request", kind=SpanKind.SERVER, start_time=start, attributes={
            "support.request.number": row["i"], "support.question.kind": row["kind"], "support.question.text": scene[0]})
        context = trace.set_span_in_context(root)
        searched = start + int(r.uniform(0.08, 0.22) * SECOND)
        tracer.start_span("retrieval store-papers", context=context, kind=SpanKind.CLIENT, start_time=start, attributes={
            "gen_ai.operation.name": "retrieval", "support.paper.title": scene[1], "support.paper.text": scene[2],
        }).end(end_time=searched)
        model = "new-model" if row["i"] >= CHANGE_HOUR * 300 else "old-model"
        end = model_call(tracer, context, model, row, scene, searched, r)
        root.end(end_time=end + SECOND // 50)
        served.append(as_otlp_json(memory.get_finished_spans()))
        memory.clear()
        if row["wrong_old"]:
            truth["old"].append(row["i"])
        if model == "new-model":
            if row["wrong_new"]:
                truth["new"].append(row["i"])
            ids = root.get_span_context()
            parent = NonRecordingSpan(SpanContext(ids.trace_id, ids.span_id, True, TraceFlags(TraceFlags.SAMPLED)))
            model_call(tracer, trace.set_span_in_context(parent), "old-model", row, scene, searched, rng("old", row["i"]))
            old.append(as_otlp_json(memory.get_finished_spans()))
            memory.clear()
    for name, lines in (("day.otlp.jsonl.gz", served), ("old_model.otlp.jsonl.gz", old)):
        with gzip.GzipFile(DATA / name, "wb", mtime=0) as f:
            f.write(("\n".join(lines) + "\n").encode())
    with gzip.GzipFile(DATA / "truth.json.gz", "wb", mtime=0) as f:
        f.write(json.dumps(truth).encode())


if __name__ == "__main__":
    main()
