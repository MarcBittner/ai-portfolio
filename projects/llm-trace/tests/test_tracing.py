import math

from llmtrace import llm, pipeline
from llmtrace.tracing import EXPORTER, otlp_json

REQUIRED_CHAT = (
    "gen_ai.operation.name", "gen_ai.provider.name", "gen_ai.request.model",
    "gen_ai.response.model", "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens",
    "gen_ai.response.finish_reasons", "gen_ai.request.max_tokens",
)


def _spans(out):
    return EXPORTER.get(int(out["trace_id"], 16))


def test_summarize_emits_root_plus_one_genai_span():
    out = pipeline.run_summarize("v1", "offline", doc_id="d03")
    spans = _spans(out)
    assert len(spans) == 2
    root = next(s for s in spans if s.parent is None)
    chat = next(s for s in spans if s.parent is not None)
    assert chat.parent.span_id == root.context.span_id
    assert chat.name == f"chat {llm.OFFLINE_MODEL}"
    for k in REQUIRED_CHAT:
        assert k in chat.attributes, k
    a = chat.attributes
    assert a["gen_ai.operation.name"] == "chat"
    assert a["gen_ai.request.model"] == llm.OFFLINE_MODEL
    assert a["gen_ai.response.finish_reasons"] == ("stop",)
    assert a["gen_ai.usage.input_tokens"] > 0 and a["gen_ai.usage.output_tokens"] > 0


def test_token_attributes_match_the_estimator():
    out = pipeline.run_summarize("v1", "offline", doc_id="d03")
    chat = next(s for s in _spans(out) if s.parent is not None)
    spec_system = "You are a concise summarizer."
    from llmtrace import corpus, prompts
    prompt = prompts.TEMPLATES["summarize"]["v1"]["template"].format(
        document=corpus.docs()["d03"]["text"])
    assert chat.attributes["gen_ai.usage.input_tokens"] == math.ceil(
        len(spec_system + prompt) / 4)
    assert chat.attributes["gen_ai.usage.output_tokens"] == math.ceil(
        len(out["answer"]) / 4)


def test_rag_is_two_llm_calls_and_a_retrieval_in_order():
    out = pipeline.run_rag("v2", "offline", "How soon are ferry refunds paid?", "q01")
    spans = sorted(_spans(out), key=lambda s: (s.start_time, s.parent is not None))
    assert [s.name.split()[0] for s in spans] == ["llmtrace.request", "chat",
                                                  "retrieval", "chat"]
    steps = [s.attributes.get("llmtrace.step") for s in spans[1:]]
    assert steps == ["rewrite", "retrieve", "answer"]
    assert spans[2].attributes["llmtrace.retrieval.doc_ids"][0] == "d01"
    assert len(spans[2].attributes["llmtrace.retrieval.doc_ids"]) == 3
    for a, b in zip(spans[1:-1], spans[2:], strict=True):
        assert a.end_time == b.start_time


def test_span_duration_equals_recorded_latency_and_root_spans_children():
    out = pipeline.run_rag("v1", "offline", "What is the library late fee?", "q05")
    spans = _spans(out)
    root = next(s for s in spans if s.parent is None)
    for s in spans:
        dur_ms = (s.end_time - s.start_time) / 1e6
        assert math.isclose(dur_ms, s.attributes["llmtrace.latency_ms"], abs_tol=1e-3) \
            or s is root
    kids = [s for s in spans if s.parent is not None]
    assert math.isclose(
        sum(s.attributes["llmtrace.latency_ms"] for s in kids),
        root.attributes["llmtrace.latency_ms"], abs_tol=1e-2)


def test_finish_reason_length_when_output_hits_max_tokens(monkeypatch):
    monkeypatch.setitem(pipeline.prompts.TEMPLATES["summarize"]["v2"], "max_tokens", 5)
    out = pipeline.run_summarize("v2", "offline", doc_id="d02")
    chat = next(s for s in _spans(out) if s.parent is not None)
    assert chat.attributes["gen_ai.response.finish_reasons"] == ("length",)
    assert chat.attributes["gen_ai.usage.output_tokens"] <= 5


def test_offline_runs_are_deterministic_apart_from_ids():
    q = "Where does the data center send waste heat?"
    a = pipeline.run_rag("v2", "offline", q, "q13")
    b = pipeline.run_rag("v2", "offline", q, "q13")
    assert a["answer"] == b["answer"] and a["f1"] == b["f1"]
    da, db = (pipeline.trace_detail(_spans(x)) for x in (a, b))
    assert da["latency_ms"] == db["latency_ms"]
    assert [s["input_tokens"] for s in da["spans"]] == [
        s["input_tokens"] for s in db["spans"]]


def test_otlp_json_shape():
    out = pipeline.run_rag("v1", "offline", "How much is the annual bike plan?", "q09")
    body = otlp_json([_spans(out)])
    spans = body["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert len(spans) == 4
    assert all(len(s["traceId"]) == 32 and len(s["spanId"]) == 16 for s in spans)
    chat = next(s for s in spans if s["name"].startswith("chat"))
    attrs = {a["key"]: a["value"] for a in chat["attributes"]}
    assert attrs["gen_ai.request.model"] == {"stringValue": llm.OFFLINE_MODEL}
    assert "intValue" in attrs["gen_ai.usage.input_tokens"]
    assert attrs["gen_ai.response.finish_reasons"]["arrayValue"]["values"] == [
        {"stringValue": "stop"}]
    assert int(chat["endTimeUnixNano"]) > int(chat["startTimeUnixNano"])


def test_ring_buffer_evicts_oldest(monkeypatch):
    monkeypatch.setattr(EXPORTER, "max_traces", 3)
    ids = [pipeline.run_summarize("v1", "offline", doc_id="d01")["trace_id"]
           for _ in range(5)]
    assert EXPORTER.get(int(ids[0], 16)) is None
    assert EXPORTER.get(int(ids[-1], 16)) is not None
    assert len(EXPORTER.traces()) == 3
