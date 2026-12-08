import pytest

from usage_sensor import coach, llm
from usage_sensor.data import AWS_KEY, DECISIONS, LABELS, SAMPLES, ev
from usage_sensor.detect import classify, findings, redact
from usage_sensor.evaluate import GATE, run
from usage_sensor.pipeline import Pipeline, bench


@pytest.mark.parametrize("sample", SAMPLES, ids=[s["id"] for s in SAMPLES])
def test_labelled_events(sample):
    d = Pipeline().ingest(dict(sample))
    ai, app, cat = LABELS[sample["id"]]
    assert d["ai"] is ai
    assert d["app"] == app
    if ai:
        assert d["category"] == cat
    assert d["decision"] == DECISIONS[sample["id"]]


def test_findings_and_redaction():
    text = f"key {AWS_KEY} ssn 123-45-6789 mail a.b@corp.example"
    found = findings(text)
    assert {f["kind"] for f in found} == {"aws_access_key", "ssn", "email"}
    red = redact(text, found)
    assert AWS_KEY not in red and "123-45-6789" not in red and "[SSN]" in red


def test_card_needs_luhn():
    assert [f["kind"] for f in findings("pay 4242 4242 4242 4242 now")] == ["card"]
    assert findings("order 1234 5678 9012 3456") == []


def test_same_event_different_tenant_policy():
    base = ev("x", "finco", "u", "browser", "paste", host="pairpilot.example",
              path="/v1/complete", shape=["prompt", "model"], text=f"k={AWS_KEY}")
    p = Pipeline()
    strict = p.ingest(base)
    lenient = p.ingest({**base, "tenant": "devshop"})
    assert (strict["decision"], lenient["decision"]) == ("block", "coach")


def test_unknown_tenant_rejected_and_stores_isolated():
    p = Pipeline()
    with pytest.raises(KeyError):
        p.ingest(ev("x", "nope", "u", "browser", "visit"))
    for s in SAMPLES:
        p.ingest(dict(s))
    fin = {u for r in p.stores["finco"].decisions for u in [r["user"]]}
    dev = {u for r in p.stores["devshop"].decisions for u in [r["user"]]}
    assert all(r["tenant"] == "finco" for r in p.stores["finco"].decisions)
    assert "u-dee" in dev and "u-dee" not in fin


def test_no_raw_payload_stored():
    p = Pipeline()
    for s in SAMPLES:
        p.ingest(dict(s))
    blob = str([p.stores[t].decisions for t in p.stores])
    assert AWS_KEY not in blob and "123-45-6789" not in blob and "MIIE" not in blob


def test_inventory_counts_users_once_and_orders_by_risk():
    p = Pipeline()
    for s in SAMPLES:
        p.ingest(dict(s))
    inv = p.inventory("finco")
    row = next(r for r in inv if r["app"] == "orbitchat")
    assert row["users"] == 2 and row["events"] == 3 and row["sanctioned"]
    assert inv[0]["max_risk"] == max(r["max_risk"] for r in inv)
    assert any(r["app"].startswith("unlisted:") for r in inv)


def test_ambiguous_without_model_goes_to_review():
    c = classify(SAMPLES[-1])
    assert c.ai is None and c.source == "abstain"


class _Reply:
    def __init__(self, text, tier="free", label=""):
        self.text, self.tier, self.label = text, tier, label


def test_model_judges_ambiguous_and_bad_output_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _Reply('{"ai": true, "category": "chat-assistant"}'))
    c = classify(SAMPLES[-1], use_llm=True)
    assert (c.ai, c.source, c.category) == (True, "model", "chat-assistant")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _Reply('{"ai": true, "category": "made-up"}'))
    assert classify(SAMPLES[-1], use_llm=True).ai is None
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _Reply("sure thing"))
    assert classify(SAMPLES[-1], use_llm=True).ai is None

    def limited(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", limited)
    assert classify(SAMPLES[-1], use_llm=True).ai is None


def test_coach_validator_and_fallback(monkeypatch):
    d = {"coach": "Remove the credential.", "decision": "block", "reason": "secret"}
    assert coach.validate("Please remove that key and use the vault instead, thanks.", "X", [])
    assert not coach.validate("ok", "X", [])
    assert not coach.validate("Hi [Employee's Name], please remove the key. Best regards, [Your Name]", "X", [])
    assert not coach.validate("Your key AKIA was seen in the message you sent today", "X", [])
    assert not coach.validate("We saw secretvalue123 in your message and wanted to say hi", "X", ["secretvalue123"])
    monkeypatch.setattr(llm, "chat", lambda *a, **k: None)
    assert coach.polish(d, "X", [])["text"] == "Remove the credential."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _Reply("Please move that key into the vault and retry, thanks."))
    out = coach.polish(d, "X", [])
    assert out["text"].startswith("Please move") and out["source"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _Reply("bad"))
    assert coach.polish(d, "X", [])["text"] == "Remove the credential."
    assert coach.polish({"coach": "", "decision": "allow", "reason": "app"}, "X", [])["source"] == "none"


def test_eval_gate_passes_for_pipeline_and_fails_for_baseline():
    r = run()
    assert r["pipeline"]["passed"] and not r["baseline"]["passed"]
    assert all(r["pipeline"][k] >= v for k, v in GATE.items())
    assert r["baseline"]["ai_recall"] < 1 and r["baseline"]["abstains_when_unsure"] == 0


def test_bench_runs():
    b = bench(SAMPLES, 200)
    assert b["events"] == 200 and b["events_per_second"] > 0
