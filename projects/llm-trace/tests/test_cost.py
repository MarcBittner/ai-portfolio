import math

import pytest

from llmtrace import pipeline
from llmtrace.pricing import cost_usd, list_cost_usd
from llmtrace.tracing import EXPORTER

HAIKU = "claude-haiku-4-5-20251001"


def test_cost_math_hand_checked():
    # 1000 in * $1/M + 200 out * $5/M = 0.001 + 0.001
    assert math.isclose(cost_usd(HAIKU, 1000, 200), 0.002, rel_tol=1e-12)
    # 10000 * 0.15/M + 2000 * 0.60/M = 0.0015 + 0.0012
    assert math.isclose(cost_usd("gpt-4o-mini", 10_000, 2_000), 0.0027, rel_tol=1e-12)
    assert cost_usd("nvidia/nemotron-3.5-lightning:free", 5000, 5000) == 0.0
    assert cost_usd("offline-extractive-v1", 5000, 5000) == 0.0
    assert math.isclose(list_cost_usd(1_000_000, 1_000_000), 6.0)
    assert cost_usd(HAIKU, 0, 0) == 0.0


def test_offline_billed_cost_is_zero_and_list_cost_is_repriced_tokens():
    out = pipeline.run_summarize("v2", "offline", doc_id="d05")
    root = next(s for s in EXPORTER.get(int(out["trace_id"], 16)) if s.parent is None)
    a = root.attributes
    assert a["llmtrace.cost.usd"] == 0.0
    expect = (a["llmtrace.tokens.input"] * 1.0
              + a["llmtrace.tokens.output"] * 5.0) / 1e6
    assert math.isclose(a["llmtrace.cost.list_usd"], expect, rel_tol=1e-6, abs_tol=1e-8)


def test_request_cost_is_sum_of_span_costs():
    out = pipeline.run_rag("v2", "offline", "How much is the annual bike plan?", "q09")
    spans = EXPORTER.get(int(out["trace_id"], 16))
    root = next(s for s in spans if s.parent is None)
    kids = [s for s in spans if s.parent is not None and "gen_ai.usage.input_tokens"
            in s.attributes]
    assert len(kids) == 2
    assert math.isclose(sum(s.attributes["llmtrace.cost.list_usd"] for s in kids),
                        root.attributes["llmtrace.cost.list_usd"], abs_tol=1e-8)
    assert root.attributes["llmtrace.tokens.input"] == sum(
        s.attributes["gen_ai.usage.input_tokens"] for s in kids)


def test_v2_rag_costs_more_than_v1_because_it_sends_more_context():
    c = pipeline.compare("rag", "offline")
    v1, v2 = c["versions"]
    assert v2["mean_input_tokens"] > v1["mean_input_tokens"]
    assert v2["list_cost_usd_per_request"] > v1["list_cost_usd_per_request"]
    assert c["delta_v2_vs_v1"]["list_cost_usd_per_request"] == pytest.approx(
        v2["list_cost_usd_per_request"] - v1["list_cost_usd_per_request"], abs=1e-8)


def test_stats_percentiles_and_per_request_cost():
    for did in ("d01", "d02", "d03", "d04"):
        pipeline.run_summarize("v1", "offline", doc_id=did)
    rows = pipeline.list_traces()
    lat = sorted(r["latency_ms"] for r in rows)
    s = pipeline.stats()
    assert s["n_traces"] == 4
    assert math.isclose(s["latency_ms"]["p50"], (lat[1] + lat[2]) / 2, abs_tol=1e-3)
    assert math.isclose(s["latency_ms"]["p95"], lat[2] + (lat[3] - lat[2]) * 0.85,
                        abs_tol=1e-3)
    assert math.isclose(s["list_cost_usd_per_request"],
                        sum(r["list_cost_usd"] for r in rows) / 4, abs_tol=1e-8)
