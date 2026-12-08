import json

from fastapi.testclient import TestClient

from automation_gate import api, llm, samples

c = TestClient(api.app)


def sample(sid, key="code"):
    return samples.BY_ID[sid][key]


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "citizen-automation-safety-gate" in c.get("/").text


def test_check_sample_runs_rehearsal():
    d = c.post("/api/check", json={"sample_id": "listing-sms"}).json()
    assert d["verdict"] == "ENGINEER_REVIEW" and d["observed"]["sms"]["messages"] > 3000
    assert any(f["source"] == "observed" for f in d["findings"])


def test_blocked_script_never_runs():
    d = c.post("/api/check", json={"sample_id": "deals-to-sheet"}).json()
    assert d["verdict"] == "BLOCK" and d["observed"] is None and d["rehearsal"].startswith("not run")


def test_edited_code_is_analysed_not_run():
    code = sample("listing-sms").replace("10k", "20k")
    d = c.post("/api/check", json={"sample_id": "listing-sms", "code": code}).json()
    assert d["observed"] is None and d["rehearsal"].startswith("skipped")


def test_pasted_malicious_code_is_blocked_and_not_executed():
    code = "import os\ndef run(crm, sms, email, payments, dry_run=True):\n    os.system('touch /tmp/pwn')\n"
    d = c.post("/api/check", json={"code": code}).json()
    assert d["verdict"] == "BLOCK"


def test_unknown_sample_and_empty_code():
    assert c.post("/api/check", json={"sample_id": "nope"}).status_code == 404
    assert c.post("/api/check", json={}).status_code == 422


def test_explain_without_gateway_is_rules(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    d = c.post("/api/explain", json={"sample_id": "listing-sms", "model": True}).json()
    assert d["source"] == "rules" and "unavailable" in d["note"]


def test_explain_model_reply_checked(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (
        json.dumps({"summary": "It would text 40000 people.", "next_step": "ok"}), "fallback", "Qwen"))
    d = c.post("/api/explain", json={"sample_id": "listing-sms", "model": True}).json()
    assert d["source"] == "rules" and d["rejected"]
    msgs = c.post("/api/check", json={"sample_id": "listing-sms"}).json()["observed"]["sms"]["messages"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (
        json.dumps({"summary": f"It would text {msgs} people.", "next_step": "Ask an engineer."}),
        "fallback", "Qwen"))
    d = c.post("/api/explain", json={"sample_id": "listing-sms", "model": True}).json()
    assert d["source"] == "model" and d["tier"] == "fallback"


def test_stored_fix_flips_the_verdict():
    d = c.post("/api/fix", json={"sample_id": "listing-sms"}).json()
    assert d["after"]["verdict"] == "SHIP" and d["after"]["observed"]["sms"]["duplicates"] == 0


def test_fix_for_clean_script_is_conflict_and_edited_needs_model():
    assert c.post("/api/fix", json={"sample_id": "weekly-digest"}).status_code == 409
    code = sample("referral-refund") + "# edited\n"
    assert c.post("/api/fix", json={"sample_id": "referral-refund", "code": code}).status_code == 409


def test_model_fix_accepted_or_rejected_by_gate(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("```python\n" + sample("referral-refund", "fix") + "```", "fallback", "Qwen"))
    d = c.post("/api/fix", json={"sample_id": "referral-refund", "model": True}).json()
    assert d["source"] == "model" and d["after"]["verdict"] == "SHIP"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("def run(crm):\n    pass\n", "fallback", "Qwen"))
    d = c.post("/api/fix", json={"sample_id": "referral-refund", "model": True}).json()
    assert d["source"] == "reviewed" and d["model_fix_rejected"] and d["rejected"]


def test_model_fix_without_gateway_falls_back(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    d = c.post("/api/fix", json={"sample_id": "deals-to-sheet", "model": True}).json()
    assert d["after"]["verdict"] == "SHIP" and "unavailable" in d["note"]


def test_eval_endpoint():
    assert c.get("/api/eval").json()["pass"]


def test_busy_gateway_is_retried_then_succeeds(monkeypatch):
    import io
    import urllib.error

    calls = []

    class Ok:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "hi"}}], "x_tier": "fallback"}).encode()

    def fake(req, timeout=0):
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "0"},
                                         io.BytesIO(b'{"error": {"limit": "busy"}}'))
        return Ok()

    monkeypatch.setattr(llm, "GATEWAY", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    assert llm.chat("s", "p", 10)[:2] == ("hi", "fallback") and len(calls) == 3
