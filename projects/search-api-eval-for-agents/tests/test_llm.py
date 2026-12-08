from search_eval import agent, llm


def _gw(monkeypatch, text, tier="fallback"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(text, tier, "small fallback model"))


def test_offline_answer_is_extractive(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = agent.ask("devdocs", "q2", None, use_llm=True)
    assert out["source"].startswith("offline") and "600 requests per minute" in out["answer"]


def test_good_model_answer_is_shown_and_labelled(monkeypatch):
    _gw(monkeypatch, "The limit is 600 requests per minute [1].")
    out = agent.ask("devdocs", "q2", "keyword", use_llm=True)
    assert out["answer"].startswith("The limit") and out["source"] == "small fallback model" and not out["rejected"]


def test_invented_number_is_rejected(monkeypatch):
    _gw(monkeypatch, "The limit is 900 requests per minute [1].")
    out = agent.ask("devdocs", "q2", "keyword", use_llm=True)
    assert out["rejected"] and "900" in out["rejected"]["why"] and out["source"].startswith("offline rules")
    assert "600 requests per minute" in out["answer"]


def test_case_rejects_new_numbers(monkeypatch):
    from search_eval.metrics import benchmark
    b = benchmark("scout")
    _gw(monkeypatch, "Hybrid + freshness wins with nDCG 0.99 and costs $99,999.")
    out = agent.case(b, use_llm=True)
    assert out["rejected"] and "Recommend" in out["text"]
    f = agent.facts_for_case(b)
    _gw(monkeypatch, f"Hybrid + freshness scores {f['ndcg']} nDCG and costs ${f['cost']} a month.")
    ok = agent.case(b, use_llm=True)
    assert not ok["rejected"] and f["cost"] in ok["text"]


def test_limit_reached(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(*a, **k):
        raise llm.LimitReached
    monkeypatch.setattr(llm, "chat", boom)
    assert "limit reached" in agent.ask("scout", "q1", None, use_llm=True)["source"]


def test_busy_label(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def busy(*a, **k):
        raise llm.LimitReached(busy=True)
    monkeypatch.setattr(llm, "chat", busy)
    assert "busy" in agent.ask("scout", "q1", None, use_llm=True)["source"]
