"""The release check: no change of a rule or prompt may let one more unsupported promise through, or lose one."""

import pytest

from callprep import checks, evalrun, model


def test_no_new_unsupported_promise_and_no_promise_lost():
    assert evalrun.regressions() == []


def test_a_weaker_rule_turns_the_check_red(monkeypatch):
    monkeypatch.setattr(checks, "ACCEPT", r".")
    monkeypatch.setattr(checks, "WISH", r"(?!)")
    assert any("unsupported_shown" in found for found in evalrun.regressions())


def test_a_changed_prompt_cannot_reuse_old_answers(monkeypatch):
    monkeypatch.setattr(model, "SECOND", model.SECOND + "Be generous.\n")
    with pytest.raises(model.MissingRecording):
        evalrun.regressions()
