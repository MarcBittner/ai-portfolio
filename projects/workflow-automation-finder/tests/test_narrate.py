import json
import socket

from waf import narrate

FACTS = "Top candidate: Key delivery (9.6 h/week). Validation: 10/10 pass."


class _Resp:
    def __init__(self, text, tier="free"):
        self.body = json.dumps({"choices": [{"message": {"content": text}}],
                                "x_tier": tier, "x_label": "free model"}).encode()

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_no_gateway_uses_template():
    out = narrate.narrate(FACTS)
    assert out["source"] == "template" and out["text"] == FACTS


def test_model_text_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw.invalid")
    monkeypatch.setattr(narrate.urllib.request, "urlopen",
                        lambda *a, **k: _Resp("It will save 40 hours a week."))
    out = narrate.narrate(FACTS)
    assert out["source"] == "template" and "rejected" in out["label"]


def test_model_text_with_computed_numbers_is_kept_and_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw.invalid")
    monkeypatch.setattr(narrate.urllib.request, "urlopen",
                        lambda *a, **k: _Resp("About 9.6 h/week, all 10 deliveries pass."))
    out = narrate.narrate(FACTS)
    assert out["source"] == "gateway:free" and out["label"] == "free model"


def test_unreachable_gateway_falls_back(monkeypatch):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{port}")
    monkeypatch.setenv("LLM_TIMEOUT", "1")
    out = narrate.narrate(FACTS)
    assert out["source"] == "template" and "unreachable" in out["label"]


def test_gateway_offline_tier_is_not_shown_as_a_model_answer(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw.invalid")
    monkeypatch.setattr(narrate.urllib.request, "urlopen",
                        lambda *a, **k: _Resp("Generic canned text.", tier="offline"))
    out = narrate.narrate(FACTS)
    assert out["source"] == "template" and out["text"] == FACTS


def test_slow_gateway_is_labelled_as_busy_not_unreachable(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw.invalid")

    def slow(*a, **k):
        raise TimeoutError("timed out")

    monkeypatch.setattr(narrate.urllib.request, "urlopen", slow)
    out = narrate.narrate(FACTS)
    assert out["source"] == "template" and "too busy" in out["label"]
