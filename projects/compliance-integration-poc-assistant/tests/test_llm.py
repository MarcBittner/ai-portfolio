import io
import json

from fastapi.testclient import TestClient

from poc_assistant import llm
from poc_assistant.api import app
from poc_assistant.data import get_customer
from poc_assistant.diagnose import diagnose, narrate
from poc_assistant.integrate import build_artifact


def _fake(text, tier="free"):
    return lambda *a, **k: llm.Reply(text, tier, "m")


def test_access_request_kept_only_if_it_names_exactly_the_requested_permissions(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    c = get_customer("tallgrass")
    perms = ", ".join(p for k in build_artifact(c)["connectors"] for p in k["permissions"])
    monkeypatch.setattr(llm, "chat", _fake(f"Hi, all read-only: {perms}. Thanks"))
    art = build_artifact(c, use_llm=True)
    assert art["access_request"]["source"] == "m"
    monkeypatch.setattr(llm, "chat", _fake(f"Hi, all read-only: {perms} and iam:GetCredentialReport"))
    art = build_artifact(c, use_llm=True)
    assert "rejected" in art["access_request"]["source"] and "Hello, here is the access" in art["access_request"]["text"]


def test_narration_must_cite_evidence(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    res = diagnose("GET /x 403 {\"message\":\"Resource protected by organization SAML enforcement.\"}")
    monkeypatch.setattr(llm, "chat", _fake("Probably a typo."))
    out = narrate(res)
    assert "single sign-on" in out["text"] and "rejected" in out["source"]
    monkeypatch.setattr(llm, "chat", _fake("The 403 shows SAML enforcement; install the app.", "fallback"))
    out = narrate(res)
    assert out["text"].startswith("The 403") and out["source"] == "m"


def test_summary_numbers_checked_against_computed(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    client = TestClient(app)
    monkeypatch.setattr(llm, "chat", _fake("Coverage is 99% across 7 risks."))
    r = client.post("/api/analyze", json={"customer": "tallgrass", "use_llm": True}).json()
    assert "rejected" in r["summary"]["source"] and "Tallgrass" in r["summary"]["text"]
    monkeypatch.setattr(llm, "chat", _fake("HIPAA sits at 40%, so plan manual evidence.", "fallback"))
    r = client.post("/api/analyze", json={"customer": "tallgrass", "use_llm": True}).json()
    assert r["summary"]["text"].startswith("HIPAA sits") and r["summary"]["source"] == "m"


def test_summary_may_quote_numbers_from_the_prompt(monkeypatch):
    import re

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    client = TestClient(app)
    staff = re.findall(r"\d+", get_customer("tallgrass")["profile"])[0]
    monkeypatch.setattr(llm, "chat", _fake(f"A {staff}-person team; HIPAA sits at 40%.", "fallback"))
    r = client.post("/api/analyze", json={"customer": "tallgrass", "use_llm": True}).json()
    assert r["summary"]["text"].startswith(f"A {staff}-person") and r["summary"]["source"] == "m"


def test_gateway_offline_tier_is_discarded(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    body = json.dumps({"choices": [{"message": {"content": "[offline] echo"}}], "x_tier": "offline", "x_label": "offline text"})
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body.encode()))
    assert llm.chat("s", "p") is None


def test_visitor_limit_degrades_to_labelled_offline(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", boom)
    g = TestClient(app).post("/api/generate", json={"customer": "meridian", "use_llm": True})
    assert g.status_code == 200 and "limit reached" in g.json()["draft"]["access_request"]["source"]


def test_busy_gateway_is_retried_then_labelled(monkeypatch):
    import urllib.error

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def busy(*a, **k):
        calls.append(1)
        raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(b'{"error":{"limit":"busy","retry_after":1}}'))

    monkeypatch.setattr(llm.urllib.request, "urlopen", busy)
    try:
        llm.chat("s", "p")
        raise AssertionError("expected LimitReached")
    except llm.LimitReached as e:
        assert e.kind == "busy" and "busy" in e.label
    assert len(calls) == 3
