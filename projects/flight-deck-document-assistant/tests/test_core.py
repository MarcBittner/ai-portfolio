import pytest

from flightdocs import agent, budget, evals, llm
from flightdocs.chunk import layout_chunks, naive_chunks
from flightdocs.search import ids_in, norm_ids


def test_ids_normalised():
    assert norm_ids("alert hyd21 and M 24") == "alert hyd-21 and m-24"
    assert ids_in("HYD 21, m-24") == {"hyd-21", "m-24"}


def test_layout_keeps_procedure_and_rows_whole():
    by_id = {c.id: c for c in layout_chunks()}
    proc = by_id["QRH-1.1"]
    assert "CAUTION" in proc.text and "6. Declare" in proc.text and proc.warnings
    assert by_id["QRH-5.1/ENG-47"].text.startswith("KT-70 crew alert messages.")


def test_naive_splits_procedure():
    assert not any("CAUTION: With hydraulic" in c.text and "6. Declare" in c.text for c in naive_chunks())


def test_alert_tool_follows_reference_and_attaches_caution():
    r = agent.ask("What does HYD-21 mean?")
    assert not r["refused"]
    assert any("tool crew_alert(HYD-21)" in t for t in r["trace"])
    assert "standby pump" in r["answer"]
    assert any("nosewheel steering" in w for w in r["warnings"])


def test_equipment_list_tool():
    r = agent.ask("M-24 dispatch?")
    assert "3 days" in r["answer"] and any("equipment_list(M-24)" in t for t in r["trace"])


def test_refuses_unanswerable():
    r = agent.ask("What is the passenger baggage allowance?")
    assert r["refused"] and r["citations"] == []


def test_validator_rejects_invented_number_and_missing_citation():
    src = layout_chunks()[:1]
    assert agent._validate("Below 1800 psi use the standby pump [S1]", src) is None
    assert "numbers" in agent._validate("Below 999 psi use the standby pump [S1]", src)
    assert agent._validate("Use the pump", src) == "no citation"
    assert "not retrieved" in agent._validate("ok [S4]", src)


def test_model_answer_with_bad_number_falls_back(monkeypatch):
    budget.BUDGET.reset()
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Hold 999 knots [S1]", "fallback", "tiny", "small model"))
    r = agent.ask("M-24 dispatch?", use_model=True)
    assert "3 days" in r["answer"] and "rejected" in r["source"]


def test_model_answer_accepted_labelled_and_charged(monkeypatch):
    budget.BUDGET.reset()
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("You may dispatch for 3 days [S1].", "fallback", "tiny", "small model"))
    r = agent.ask("M-24 dispatch?", use_model=True)
    assert r["answer"].startswith("You may dispatch") and "fallback: tiny" in r["source"]
    s = budget.BUDGET.state()
    assert s["calls"] == 1 and s["tokens_out"] == budget.estimate("You may dispatch for 3 days [S1].")


def test_spent_budget_blocks_model_but_keeps_cited_answer(monkeypatch):
    monkeypatch.setattr(budget, "BUDGET", budget.Budget(limit=50))
    monkeypatch.setattr(llm, "chat", lambda *a, **k: pytest.fail("model must not be called"))
    r = agent.ask("M-24 dispatch?", use_model=True)
    assert "3 days" in r["answer"] and r["citations"] and "budget is spent" in r["source"]
    assert budget.BUDGET.state()["status"] == "stopped" and budget.BUDGET.used == 0


def test_eval_gate_passes_and_layout_beats_naive():
    res = evals.run_all()
    assert res["gate_failures"] == []
    naive, layout = res["rows"][0], res["rows"][-1]
    assert layout["mrr"] > naive["mrr"] and layout["answer"] > naive["answer"]


def test_gate_catches_regression():
    row = dict(evals.run_all()["rows"][-1], mrr=0.5)
    assert any("mrr" in f for f in evals.gate(row))


def _http_429(body: bytes):
    import io
    import urllib.error

    return urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(body))


def test_busy_gateway_is_retried_then_succeeds(monkeypatch):
    import io
    import json

    calls = []

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake(req, timeout):
        calls.append(1)
        if len(calls) < 3:
            raise _http_429(b'{"error":{"retryable":true,"retry_after":1,"limit":"busy"}}')
        return Resp(json.dumps({"choices": [{"message": {"content": "ok [S1]"}}], "x_tier": "fallback", "model": "m"}).encode())

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    assert llm.chat("s", "p").text == "ok [S1]" and len(calls) == 3


def test_visitor_limit_is_not_retried(monkeypatch):
    calls = []

    def fake(req, timeout):
        calls.append(1)
        raise _http_429(b'{"error":{"limit":"hourly"}}')

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    with pytest.raises(llm.Unavailable, match="rate limited"):
        llm.chat("s", "p")
    assert len(calls) == 1
