import pytest

from waf import evalrun, integration, mining, notes, payoff
from waf.data import CUSTOMERS, samples, sign

CLEAN = ["northbound", "larkspur"]


@pytest.mark.parametrize("cid", CUSTOMERS)
def test_top_candidate_is_the_event_driven_repetitive_step(cid):
    top = mining.candidates(cid)[0]
    assert top["step"] == evalrun.EXPECTED_TOP[cid] and top["automatable"]
    assert mining.naive_top(cid) != top["step"]


def test_judgement_and_email_steps_score_zero():
    for c in mining.candidates("northbound")[1:]:
        assert c["score"] == 0 and not c["automatable"]


@pytest.mark.parametrize("cid", CLEAN)
def test_clean_customer_artifact_passes_every_delivery(cid):
    config = integration.build(cid)["config"]
    report = integration.validate(cid, config)
    assert report["passed"] and report["failed"] == 0 and report["samples"] == 10


def test_built_artifact_is_a_draft_until_validated():
    assert integration.build("northbound")["status"] == "draft"


def test_broken_customer_fails_only_on_captured_deliveries():
    config = integration.build("ridgeback")["config"]
    report = integration.validate("ridgeback", config)
    assert not report["passed"] and report["failing_eras"] == ["live"]
    assert report["failed"] == 4


def test_broken_customer_cause_and_patch():
    config = integration.build("ridgeback")["config"]
    d = integration.diagnose("ridgeback", config)
    assert d["cause"] == "field_renamed" and "ticket.account.id" in d["detail"]
    assert d["fixed"] and d["validation"]["passed"]
    assert integration.validate("ridgeback", d["config"])["passed"]


def test_unfixable_fault_is_not_patched():
    config = integration.synthesise("northbound")
    bad = evalrun.inject("northbound", config, "field_missing")
    d = integration.diagnose("northbound", config, bad)
    assert d["cause"] == "field_missing" and not d["fixed"]


def test_bad_signature_is_rejected_before_mapping():
    config = integration.synthesise("larkspur")
    tampered = evalrun.inject("larkspur", config, "signature_invalid")
    report = integration.validate("larkspur", config, tampered)
    assert {p["cause"] for r in report["results"] for p in r["problems"]} == {
        "signature_invalid"}


def test_signature_scheme_is_learned_not_assumed():
    assert integration.synthesise("larkspur")["signature"]["prefix"] == "sha256="
    assert integration.synthesise("northbound")["signature"]["prefix"] == ""


def test_generated_handler_matches_the_validator(monkeypatch):
    from fastapi.testclient import TestClient

    cid = "larkspur"
    monkeypatch.setenv("WEBHOOK_SECRET", CUSTOMERS[cid]["secret"])
    ns: dict = {}
    exec(integration.build(cid)["handler_py"], ns)  # our own rendered template
    client = TestClient(ns["app"])
    from waf.data import canonical

    for s in samples(cid):
        r = client.post("/webhook", content=canonical(s["body"]), headers=s["headers"])
        assert r.status_code == 200 and r.json()["record"] == s["expected"]
        assert client.post("/webhook", content=canonical(s["body"]),
                           headers=s["headers"]).json()["status"] == "duplicate"
    body = samples(cid)[0]["body"]
    assert client.post("/webhook", content=canonical(body),
                       headers={"Processor-Signature": "sha256=00"}).status_code == 401


def test_sign_is_stable():
    body = {"a": 1, "b": {"c": 2}}
    assert sign("k", body) == sign("k", {"b": {"c": 2}, "a": 1})


def test_risks_cite_real_notes():
    for cid, c in CUSTOMERS.items():
        ids = {n["id"] for n in c["notes"]}
        found = notes.risks(cid)
        assert found
        for r in found:
            assert r["sources"] and {s["id"] for s in r["sources"]} <= ids


def test_irrelevant_note_is_not_a_risk():
    cited = {s["id"] for r in notes.risks("ridgeback") for s in r["sources"]}
    assert "N-304" not in cited


def test_payoff_clean_vs_broken():
    ok, broken = payoff.measure("northbound"), payoff.measure("ridgeback")
    assert ok["verdict"] == "paid off" and ok["reduction"] > 0.9
    assert broken["verdict"] == "partly paid off"
    assert broken["reduction_if_integration_fixed"] > broken["reduction"] + 0.3


def test_eval_gate_passes_offline():
    result = evalrun.run()
    assert result["passed"]
    assert result["candidates"]["most_hours_baseline"] < result["candidates"]["ours"]
