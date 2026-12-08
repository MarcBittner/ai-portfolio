import json

from dc_copilot import llm
from dc_copilot.data import get_customer
from dc_copilot.diagnose import diagnose, narrate
from dc_copilot.integrate import build_artifact, validate


def _fake(text, tier="free"):
    return lambda *a, **k: llm.Reply(text, tier, "m")


def test_model_scale_accepted_only_if_validator_passes(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    good = json.dumps(
        {
            "chw_supply_temp": {"scale": 0.01},
            "chw_return_temp": {"scale": 0.01},
            "flow_rate": {"scale": 0.01},
        }
    )
    monkeypatch.setattr(llm, "chat", _fake(good))
    c = get_customer("lakeside")
    art = build_artifact(c, use_llm=True)
    assert validate(c, art)["ready"]
    assert {p["origin"] for p in art["devices"][0]["points"]} == {"model-proposed"}

    bad = json.dumps(
        {
            "chw_supply_temp": {"scale": 1},
            "chw_return_temp": {"scale": 1},
            "flow_rate": {"scale": 1},
        }
    )
    monkeypatch.setattr(llm, "chat", _fake(bad))
    art = build_artifact(c, use_llm=True)
    v = validate(c, art)
    assert not v["ready"] and all(f["check"] == "range" for f in v["failing"])


def test_garbage_model_output_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake("no json here"))
    c = get_customer("lakeside")
    art = build_artifact(c, use_llm=True)
    assert validate(c, art)["ready"]
    assert "rejected" in art["generation"][0]["source"]


def test_narration_must_cite_evidence(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    res = diagnose("0.0 FW drop rule=x 10.20.0.5 > 10.30.4.9:502/tcp")
    monkeypatch.setattr(llm, "chat", _fake("Probably a cable problem."))
    out = narrate(res)
    assert "firewall" in out["text"].lower() and "rejected" in out["source"]
    monkeypatch.setattr(
        llm,
        "chat",
        _fake("The firewall drops 10.20.0.5 to 10.30.4.9:502; ask for a rule.", "fallback"),
    )
    out = narrate(res)
    assert out["text"].startswith("The firewall drops") and out["source"] == "m"


def test_gateway_offline_tier_is_discarded(monkeypatch):
    import io

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    body = json.dumps(
        {
            "choices": [{"message": {"content": "[offline] echo"}}],
            "x_tier": "offline",
            "x_label": "offline text",
        }
    )
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body.encode()))
    assert llm.chat("s", "p") is None
