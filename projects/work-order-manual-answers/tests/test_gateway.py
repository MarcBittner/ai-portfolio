import json

from manualdesk import corpus, model, service

ORDER = corpus.ORDERS[0].number


def test_a_live_answer_is_checked_and_charged_by_its_own_tokens(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    made_up = json.dumps({"claims": [{"need": 2, "page": 7, "sentence": "Use any gasket."}]})
    monkeypatch.setattr(model, "live", lambda text: (made_up, 1000, 100))
    out = service.ask(service.Desk(), "v", ORDER, "", 0.5)
    assert out["source"] == "live" and out["refused"] and out["dropped"] == 1
    assert out["spent"] == 0.003


def test_when_the_live_call_fails_the_recorded_answer_is_given(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    out = service.ask(service.Desk(), "v", ORDER, "", 0.5)
    assert out["source"] == "recorded" and out["steps"]
