import pytest
from fastapi.testclient import TestClient

from voice_support import evaluate, measure, narrate
from voice_support.api import app
from voice_support.data import TICKETS
from voice_support.pipeline import ANALYSES

client = TestClient(app)


def test_numbers_are_pinned():
    e = evaluate.run()
    assert e["tickets"] == 31
    assert e["classifier_accuracy"] == pytest.approx(30 / 31, abs=1e-3)
    assert e["text_only_accuracy"] == pytest.approx(26 / 31, abs=1e-3)
    assert [m["id"] for m in e["misses"] if m["classifier"] != m["truth"]] == ["T-107"]


def test_gate_no_unsafe_auto_send_and_every_human_ticket_caught():
    e = evaluate.run()
    assert e["unsafe_auto_sends"] == []
    assert e["human_required_recall"] == 1.0
    assert all(e["gate"].values())


def test_nothing_auto_without_verified_fix_and_agreement():
    for a in ANALYSES.values():
        if a["route"] == "auto":
            assert a["replay"]["verified"] and a["agree"] and a["account"]["health"] != "at_risk"


def test_disagreement_goes_to_a_person():
    a = ANALYSES["T-107"]
    assert not a["agree"] and a["route"] == "human" and "disagree" in a["reasons"][0]


def test_at_risk_account_gets_a_person_even_with_a_safe_fix():
    a = ANALYSES["T-112"]
    assert a["replay"]["verified"] and a["route"] == "human" and "reach out" in a["reasons"][0]


@pytest.mark.parametrize("tid", ["T-125", "T-128", "T-129", "T-130", "T-131", "T-121", "T-123"])
def test_judgment_tickets_never_auto(tid):
    assert ANALYSES[tid]["route"] == "human"


def test_removed_count_and_recurring_rule():
    r = measure.removed()
    assert (r["tickets"], r["auto"], r["human"]) == (31, 17, 14)
    fixes = {f["cause"]: f for f in measure.recurring()["fixes"]}
    assert set(fixes) == {"language_mismatch", "sample_rate_missing", "keepalive_missing", "latency_config"}
    assert [o["account"] for o in fixes["keepalive_missing"]["outreach"]] == ["lumen"]
    assert [o["account"] for o in fixes["sample_rate_missing"]["outreach"]] == ["harbor"]


def test_template_reply_passes_its_own_check_for_every_technical_ticket():
    for t in TICKETS:
        a = ANALYSES[t["id"]]
        if a["replay"]["cause"]:
            assert narrate.valid(narrate.template(a), a)


def test_model_wording_check():
    a = ANALYSES["T-101"]
    assert narrate.valid("Set sample_rate=8000 and resend.", a)
    assert not narrate.valid("Set sample_rate=16000 and resend.", a)
    assert not narrate.valid("Set sample_rate=8000. We will refund you.", a)
    assert narrate.valid("Setting sample_rate to 8000 resolved the issue.", a)
    assert narrate.valid("Please use `sample rate: 8000`.", a)
    assert not narrate.valid("Setting sample_rate to 80000 resolved the issue.", a)
    assert not narrate.valid("The sample rate was corrected.", a)
    assert narrate.valid("Set interim_results=true and endpointing_ms=300.", ANALYSES["T-116"])
    assert not narrate.valid("Set interim_results=true.", ANALYSES["T-116"])


def test_draft_without_gateway_is_labelled_template(monkeypatch):
    monkeypatch.setattr(narrate, "GATEWAY", "")
    d = narrate.draft(ANALYSES["T-101"], True)
    assert d["source"] == "template" and "no model gateway" in d["label"]


def test_draft_accepts_good_model_and_rejects_bad(monkeypatch):
    monkeypatch.setattr(narrate, "GATEWAY", "http://x")
    good = {"x_tier": "fallback", "model": "qwen", "x_label": "small CPU model",
            "choices": [{"message": {"content": "Please set sample_rate=8000 and resend."}}]}
    monkeypatch.setattr(narrate, "_ask_with_retry", lambda p, v: good)
    d = narrate.draft(ANALYSES["T-101"], True)
    assert d["source"] == "model" and "small CPU model" in d["label"]
    bad = {**good, "choices": [{"message": {"content": "Try again later."}}]}
    monkeypatch.setattr(narrate, "_ask_with_retry", lambda p, v: bad)
    assert narrate.draft(ANALYSES["T-101"], True)["source"] == "template"
    monkeypatch.setattr(narrate, "_ask_with_retry", lambda p, v: {**good, "x_tier": "offline"})
    assert "offline tier" in narrate.draft(ANALYSES["T-101"], True)["label"]


def test_api_surface():
    assert client.get("/health").json()["status"] == "ok"
    q = client.get("/api/queue").json()
    assert len(q["tickets"]) == 31 and q["removed"]["auto"] == 17
    assert client.get("/api/tickets/T-101").json()["route"] == "auto"
    assert client.get("/api/tickets/nope").status_code == 404
    assert "Voice API" in client.get("/").text
    assert client.get("/api/eval").json()["gate"]
    d = client.post("/api/tickets/T-101/draft", json={"use_model": False}).json()
    assert "sample_rate=8000" in d["text"]


def test_try_own_replays_and_validates_input():
    r = client.post("/api/try", json={"sample": "call-8k-en", "encoding": "mulaw"}).json()
    assert r["cause"] == "sample_rate_missing" and r["verified"]
    assert client.post("/api/try", json={"sample": "nope"}).status_code == 422
    assert client.post("/api/try", json={"sample": "call-8k-en", "plan": "x"}).status_code == 422
    assert client.post("/api/try", json={"sample": "call-8k-en", "endpointing_ms": 99999}).status_code == 422
