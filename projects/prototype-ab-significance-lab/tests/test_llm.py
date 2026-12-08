import json

from abl import llm
from abl.experiment import run_llm

LABELS = ["billing", "bug", "howto", "cancel"]


def test_parse_accepts_one_label_only():
    assert llm.parse("Billing.", LABELS) == "billing"
    assert llm.parse("bug or billing", LABELS) is None
    assert llm.parse("I am not sure", LABELS) is None


def test_no_gateway_reports_unavailable(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert run_llm("support")["available"] is False


class _Resp:
    def __init__(self, text, tier):
        self.body = json.dumps({"choices": [{"message": {"content": text}}], "x_tier": tier, "x_label": "m"}).encode()

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_offline_tier_is_scored_wrong_not_hidden(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: _Resp("billing", "offline"))
    out = run_llm("support")
    assert out["available"] and out["acc"]["C"] == 0.0
    assert "no usable answer" in out["note"]


def test_fallback_answers_are_counted(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: _Resp("bug", "fallback"))
    out = run_llm("support")
    assert out["tier"] == "fallback" and 0 < out["acc"]["C"] < 1
