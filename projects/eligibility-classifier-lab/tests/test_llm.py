import re
import urllib.error

import pytest

from eligibility_lab import llmclf
from eligibility_lab.data import BASE_CASES
from eligibility_lab.rulebook import RULE_BY_ID

GOLD = {c.title: c.gold for c in BASE_CASES}


@pytest.mark.parametrize(("text", "want"), [
    ("R7", "R7"), ("Answer: r4.", "R4"), ("R4 or R7", None), ("R9", None), ("no idea", None), ("", None)])
def test_parse_rule(text, want):
    assert llmclf.parse_rule(text, ["R4", "R7", "R3"]) == want


def test_prompt_offers_retrieved_rules():
    p = llmclf.build_prompt("Digital blood pressure monitor", "Upper arm cuff")
    assert "R1:" in p and "Product: Digital blood pressure monitor" in p


def _reply(text, tier="fallback"):
    return lambda *a, **k: {"choices": [{"message": {"content": text}}], "x_tier": tier,
                            "x_label": "small CPU model", "model": "qwen"}


def test_fallback_tier_is_reported(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llmclf, "chat", _reply("R4"))
    r = llmclf.classify_text("Yoga mat", "")
    assert (r["label"], r["rule"], r["tier"]) == ("LMN", "R4", "fallback")
    assert r["tier_label"] == "small CPU model"


def test_offline_tier_yields_no_label(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llmclf, "chat", _reply("R4", tier="offline"))
    r = llmclf.classify_text("Yoga mat", "")
    assert r["label"] is None and "offline" in r["note"]


def test_garbage_reply_discarded(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llmclf, "chat", _reply("Sure! I think R4 or maybe R5"))
    assert llmclf.classify_text("Yoga mat", "")["label"] is None


def test_gateway_down_is_reported(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(*a, **k):
        raise urllib.error.URLError("down")

    monkeypatch.setattr(llmclf, "chat", boom)
    assert llmclf.classify_text("Yoga mat", "")["tier"] == "error"


def _calibrate(monkeypatch, answer):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llmclf, "chat", answer)
    cal = llmclf.Calibration()
    cal.state = {"status": "running"}
    cal._work("v")
    return cal.snapshot()


def test_calibration_passes_when_model_agrees(monkeypatch):
    def oracle(system, prompt, visitor, max_tokens=6):
        title = next(t for t in GOLD if f"Product: {t}." in prompt)
        offered = re.findall(r"^(R\d+):", prompt, re.M)
        pick = next((r for r in offered if RULE_BY_ID[r].label == GOLD[title]), offered[0])
        return _reply(pick)()
    s = _calibrate(monkeypatch, oracle)
    assert s["status"] == "done" and s["passed"] and s["agreement"] >= 0.75 and s["tiers"] == ["fallback"]


def test_calibration_fails_when_model_disagrees(monkeypatch):
    s = _calibrate(monkeypatch, _reply("R7"))
    assert s["status"] == "done" and not s["passed"] and s["agreement"] < 0.75


def test_calibration_stops_on_offline_tier(monkeypatch):
    s = _calibrate(monkeypatch, _reply("R4", tier="offline"))
    assert s["status"] == "unavailable" and s["passed"] is False and len(s["results"]) == 1
