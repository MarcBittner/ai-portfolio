import json

import pytest

from lakedesk import model, repair

TYPES = {"open": "int"}


def says(mapping, reason="Same count of open places."):
    return lambda system, prompt: json.dumps({"mapping": mapping, "reason": reason})


def test_answer_backed_by_the_values_is_used(renamed):
    a = model.choose(repair.suggest(renamed), TYPES, says({"open": "open_a"}))
    assert a["source"] == "model" and a["mapping"] == {"open": "open_a"}


@pytest.mark.parametrize("mapping", [{"open": "open_b"}, {"open": "beds"}, {}])
def test_answer_the_values_contradict_is_dropped(renamed, mapping):
    a = model.choose(repair.suggest(renamed), TYPES, says(mapping))
    assert a["source"] == "rules" and a["mapping"] == {"open": "open_a"}
    assert "not used" in a["note"]


def broken(system, prompt):
    raise OSError("refused")


@pytest.mark.parametrize("chat", [broken, lambda s, p: "sorry", lambda s, p: '{"mapping": 3}', lambda s, p: "{}"])
def test_no_usable_answer_falls_back_to_rules(renamed, chat):
    a = model.choose(repair.suggest(renamed), TYPES, chat)
    assert a["source"] == "rules" and a["mapping"] == {"open": "open_a"}


def test_no_gateway(renamed, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "No language model" in model.choose(repair.suggest(renamed), TYPES)["note"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not give" in model.choose(repair.suggest(renamed), TYPES)["note"]
