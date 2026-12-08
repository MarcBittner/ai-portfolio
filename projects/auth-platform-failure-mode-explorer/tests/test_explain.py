from failmode import explain, llm

BLAST = {"failed_pct": 12.5, "duration": 30, "tenants_affected": 2, "budget_burn_pct": 86.8}
REC = {"title": "Extend grace", "burn_before_pct": 86.8, "burn_after_pct": 4.1}


def test_numbers_extracts_figures():
    assert explain.numbers("12.5% for 30 minutes, 1,200") == {"12.5", "30", "1200"}


def test_offline_when_no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = explain.summarize("Failure", BLAST, REC, True)
    assert "12.5%" in r["text"] and "offline" in r["source"]


def test_model_text_with_an_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("It fails 99% of requests.", "free", "m"))
    r = explain.summarize("Failure", BLAST, REC, True)
    assert "99" not in r["text"] and "rejected" in r["source"]


def test_model_text_with_only_known_numbers_is_kept(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("12.5% fail for 30 minutes.", "fallback", "small CPU model"))
    r = explain.summarize("Failure", BLAST, REC, True)
    assert r["text"].startswith("12.5%") and r["source"] == "small CPU model"
