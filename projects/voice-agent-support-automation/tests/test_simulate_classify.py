import pytest

from voice_support import classify, simulate
from voice_support.data import BASE, TICKETS


def req(**over):
    return {**BASE, "encoding": "mulaw", "sample_rate": 8000, **over}


def test_clean_request_passes():
    assert simulate.run(req(), "call-8k-en")["ok"]


@pytest.mark.parametrize("over,sample,cause", [
    ({"sample_rate": None}, "call-8k-en", "sample_rate_missing"),
    ({"sample_rate": 16000}, "call-8k-en", "sample_rate_mismatch"),
    ({"language": "en", "encoding": "linear16", "sample_rate": 16000}, "call-16k-es", "language_mismatch"),
    ({"keepalive_s": None, "encoding": "linear16", "sample_rate": 16000}, "dictation-16k-en", "keepalive_missing"),
    ({"keepalive_s": 15, "encoding": "linear16", "sample_rate": 16000}, "dictation-16k-en", "keepalive_missing"),
    ({"interim_results": False, "encoding": "linear16", "sample_rate": 16000}, "call-16k-en", "latency_config"),
    ({"model": "legacy-v1"}, "call-8k-en", "model_retired"),
    ({"key_scopes": ["tts"]}, "call-8k-en", "scope_missing"),
    ({"observed_peak": 30}, "call-8k-en", "concurrency_limit"),
])
def test_each_cause_is_found_and_fix_verifies(over, sample, cause):
    kw = {"language": "es"} if sample.endswith("-es") else {}
    r = simulate.diagnose_and_fix(req(**{**kw, **over}), sample, "growth")
    assert r["cause"] == cause
    assert r["verified"] and r["after"]["ok"]


def test_language_param_unset_means_english():
    assert simulate.run(req(language=None), "call-8k-es")["cause"] == "language_mismatch"


def test_two_faults_are_both_fixed_and_reported():
    r = simulate.diagnose_and_fix(req(sample_rate=None, model="legacy-v1"), "call-8k-en")
    assert r["cause"] == "model_retired" and r["also_found"] == ["sample_rate_missing"] and r["verified"]


def test_client_cap_resolves_concurrency_only_within_plan():
    assert simulate.run(req(observed_peak=30, client_max_concurrency=10), "call-8k-en", "growth")["ok"]
    assert simulate.run(req(observed_peak=30, client_max_concurrency=20), "call-8k-en", "growth")["cause"] == "concurrency_limit"


def test_classifier_uses_logs_over_misleading_text():
    t = next(t for t in TICKETS if t["id"] == "T-110")
    assert classify.text_only(t) == "latency_config"
    assert classify.classify(t)["category"] == "keepalive_missing"


def test_incident_evidence_needs_window_region_and_5xx():
    inc = next(t for t in TICKETS if t["id"] == "T-125")
    full = classify.classify(inc)
    assert full["category"] == "incident" and full["score"] == 8
    for changed in ({"region": "eu-west"}, {"ts": "2026-11-18T16:00Z"}, {"log": ["503 Service Unavailable"]}):
        assert classify.classify({**inc, **changed})["score"] == 2


def test_vague_ticket_is_unknown():
    t = next(t for t in TICKETS if t["id"] == "T-131")
    assert classify.classify(t)["category"] == "unknown"
