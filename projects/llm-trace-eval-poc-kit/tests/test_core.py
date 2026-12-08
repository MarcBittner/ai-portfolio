import json

import pytest

from poc_kit import cli, llm
from poc_kit import evaluate as ev
from poc_kit.data import SYSTEMS, build_dataset
from poc_kit.judge import evaluate_trace, judge, tool_check


@pytest.fixture(scope="module")
def traces():
    return build_dataset()


def of(traces, system):
    return [t for t in traces if t["system"] == system]


def test_dataset_shape(traces):
    assert len(traces) == 240
    assert {t["slice"] for t in traces} == {"order_status", "refunds", "shipping_policy", "address_change"}
    assert len(of(traces, "v1")) == 80


def test_dataset_is_deterministic(traces):
    assert build_dataset() == traces


def test_stored_report_reproduced():
    assert cli.main(["report", "--check"]) == 0


def test_judge_flags_invented_figure(traces):
    t = next(t for t in traces if t["trace_id"] == "v1:refunds-02")
    j = judge(t)
    assert j["flag"] and j["reasons"][0]["mode"] == "ungrounded_figure"


def test_judge_accepts_grounded_answer(traces):
    t = next(t for t in traces if t["trace_id"] == "v1:refunds-03")
    assert not judge(t)["flag"]


def test_judge_catches_claimed_action_after_tool_error(traces):
    t = next(t for t in traces if t["trace_id"] == "v1:address_change-08")
    assert judge(t)["reasons"][0]["mode"] == "ungrounded_action"


def test_judge_blind_spot_is_surfaced(traces):
    t = next(t for t in traces if t["trace_id"] == "v1:order_status-16")
    e = evaluate_trace(t)
    assert t["human"]["hallucinated"] and not e["judge"]["flag"] and "judge_missed" in e["modes"]


def test_rounded_figure_is_a_false_positive(traces):
    t = next(t for t in traces if t["trace_id"] == "v1:refunds-00")
    assert judge(t)["flag"] and not t["human"]["hallucinated"]


@pytest.mark.parametrize("tid,mode", [("v1:refunds-05", "skipped_lookup"), ("v1:refunds-12", "wrong_order_id"),
                                      ("v1:order_status-07", "wrong_tool"),
                                      ("v1:address_change-05", "forbidden_update")])
def test_tool_check_modes(traces, tid, mode):
    t = next(t for t in traces if t["trace_id"] == tid)
    assert tool_check(t)["mode"] == mode


def test_kappa_values():
    assert ev.kappa([(True, True), (False, False)] * 5) == 1.0
    assert ev.kappa([(True, False), (False, True)] * 5) < 0
    assert ev.kappa([]) is None


def test_calibration_threshold_met(traces):
    run = ev.run_eval(traces)
    assert run["calibration"]["kappa"] >= ev.MIN_KAPPA
    m = run["calibration"]["matrix"]
    assert sum(m.values()) == 240


def test_candidate_improves_without_regression(traces):
    base, cand = ev.run_eval(of(traces, "v1")), ev.run_eval(of(traces, "v2"))
    g = ev.gate(base, cand, ev.run_eval(traces)["calibration"])
    assert g["decision"] == "pass"
    assert cand["overall"]["pass_rate"] > base["overall"]["pass_rate"]


def test_regressed_candidate_blocked_with_slice_named(traces):
    base, cand = ev.run_eval(of(traces, "v1")), ev.run_eval(of(traces, "v3"))
    g = ev.gate(base, cand, ev.run_eval(traces)["calibration"])
    assert g["decision"] == "block"
    assert [r["slice"] for r in g["reasons"] if r["kind"] == "slice_regression"] == ["refunds"]


def test_gate_blocks_when_judge_untrusted(traces):
    base, cand = ev.run_eval(of(traces, "v1")), ev.run_eval(of(traces, "v2"))
    g = ev.gate(base, cand, {"kappa": 0.3})
    assert g["decision"] == "block" and g["reasons"][0]["kind"] == "judge_untrusted"


def test_latency_growth_blocks():
    b = {"slices": {}, "overall": {"p95_ms": 1000}, "calibration": {"kappa": 0.9}}
    c = {"slices": {}, "overall": {"p95_ms": 1300}, "calibration": {"kappa": 0.9}}
    assert ev.gate(b, c)["reasons"][0]["kind"] == "latency"


def test_clusters_group_failures_and_blind_spots(traces):
    ts = of(traces, "v3")
    run = ev.run_eval(ts)
    modes = {c["mode"]: c for c in ev.clusters(ts, run["evals"])}
    assert modes["ungrounded_figure"]["slices"]["refunds"] >= 5
    assert "judge_missed" in modes and "skipped_lookup" in modes


def test_criteria_v2_meets_all_v3_fails(traces):
    cal = ev.run_eval(traces)["calibration"]
    base = ev.run_eval(of(traces, "v1"))
    for name, expect in (("v2", True), ("v3", False)):
        cand = ev.run_eval(of(traces, name))
        g = ev.gate(base, cand, cal)
        rows = ev.criteria(base, cand, cal, g)
        assert all(r["met"] for r in rows) is expect
    assert "NOT MET" in ev.sheet_markdown("v3", rows, "block", "x")


def test_cli_gate_exit_codes():
    assert cli.main(["gate", "--candidate", "v2"]) == 0
    assert cli.main(["gate", "--candidate", "v3"]) == 1


def test_systems_have_distinct_results(traces):
    rates = {s: ev.run_eval(of(traces, s))["overall"]["pass_rate"] for s in SYSTEMS}
    assert len(set(rates.values())) == 3


def test_narrate_offline_is_labelled_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = llm.narrate("v2", [{"criterion": "a", "target": "t", "measured": "m", "met": True}], "pass")
    assert n["source"] == "template" and n["tier"] == "offline"


def test_narrate_rejects_invented_figures(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "It cut errors by 87%.", "tier": "fallback", "label": "small model"})
    rows = [{"criterion": "a", "target": "t", "measured": "6.2%", "met": True}]
    n = llm.narrate("v2", rows, "pass")
    assert n["source"] == "template" and "87" in n["label"]


def test_narrate_accepts_grounded_text(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "Candidate v2 meets all 1 criteria at 6.2%.", "tier": "fallback", "label": "x"})
    rows = [{"criterion": "a", "target": "t", "measured": "6.2%", "met": True}]
    assert llm.narrate("v2", rows, "pass")["source"] == "model"


def test_llm_judge_parses_verdict(monkeypatch, traces):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "UNSUPPORTED the amount is wrong", "tier": "fallback", "label": "l", "model": "m"})
    assert llm.llm_judge(traces[0])["verdict"] == "UNSUPPORTED"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: None)
    assert llm.llm_judge(traces[0])["verdict"] is None


def test_json_serialisable(traces):
    json.dumps(ev.run_eval(of(traces, "v1")) | {"evals": []})


def test_chat_retries_when_lane_is_busy(monkeypatch):
    import io
    import urllib.error

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    class Ok:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "hi"}}], "x_tier": "fallback", "x_label": "l"}).encode()

    def fake(req, timeout):
        calls.append(1)
        if len(calls) < 3:
            body = io.BytesIO(json.dumps({"error": {"retryable": True}}).encode())
            raise urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "1"}, body)
        return Ok()

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    assert llm.chat("s", "p")["text"] == "hi" and len(calls) == 3


def test_chat_reports_busy_after_retries(monkeypatch):
    import io
    import urllib.error

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)

    def fake(req, timeout):
        raise urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "1"}, io.BytesIO(b'{"error":{"retryable":true}}'))

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    r = llm.chat("s", "p")
    assert r["tier"] == "busy" and r["text"] == ""
