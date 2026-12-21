import pytest

from opsdesk import domain, engine


def test_parse_json_variants():
    assert engine.parse_json('x {"verdict": "hold"} y') == {"verdict": "hold"}
    for bad in ("no json", "{oops}"):
        with pytest.raises(ValueError):
            engine.parse_json(bad)


def test_model_agreeing_is_chosen(monkeypatch):
    monkeypatch.setattr(engine.llm, "chat", lambda *a, **k: {"text": '{"verdict": "promote"}', "tier": "t", "model": "m", "label": ""})
    assert engine.run(domain.BY_CHANGE["c1"], "change", True)["chosen"] == "model"


def test_model_disagreeing_is_rejected(monkeypatch):
    monkeypatch.setattr(engine.llm, "chat", lambda *a, **k: {"text": '{"verdict": "promote"}', "tier": "t", "model": "m", "label": ""})
    out = engine.run(domain.BY_CHANGE["c2"], "change", True)
    assert out["chosen"] == "deterministic" and "rejected" in out["model"]["label"]
