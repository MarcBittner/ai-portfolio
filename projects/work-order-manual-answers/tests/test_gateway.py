import json

from manualdesk import corpus, model, service

ORDER = corpus.ORDERS[0].number


def test_a_live_answer_is_checked_and_charged_by_its_own_tokens(monkeypatch):
    monkeypatch.setenv("LLM_LIVE", "1")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    made_up = json.dumps({"claims": [{"need": 2, "page": 7, "sentence": "Use any gasket."}]})
    monkeypatch.setattr(model, "live", lambda text: (made_up, 1000, 100))
    out = service.ask(service.Desk(), "v", ORDER, "", 0.5)
    assert out["source"] == "live" and out["refused"] and out["dropped"] == 1
    assert out["spent"] == 0.003


def test_when_the_live_call_fails_the_recorded_answer_is_given(monkeypatch):
    monkeypatch.setenv("LLM_LIVE", "1")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    out = service.ask(service.Desk(), "v", ORDER, "", 0.5)
    assert out["source"] == "recorded" and out["steps"]


def test_all_visitors_together_cannot_pass_the_daily_cap_on_live_calls(monkeypatch):
    monkeypatch.setenv("LLM_LIVE", "1")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setenv("LLM_DAY_CAP_USD", "0")
    monkeypatch.setattr(model, "live", lambda text: 1 / 0)
    out = service.ask(service.Desk(), "new-visitor", ORDER, "", 0.5)
    assert out["source"] == "recorded" and out["steps"]


def test_a_gateway_address_alone_does_not_switch_the_live_model_on(monkeypatch):
    monkeypatch.delenv("LLM_LIVE", raising=False)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(model, "live", lambda text: 1 / 0)
    assert service.ask(service.Desk(), "v", ORDER, "", 0.5)["source"] == "recorded"
