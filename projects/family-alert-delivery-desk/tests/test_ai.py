from alert_desk import ai, llm


def fake(text):
    return lambda *a, **k: {"text": text, "tier": "test", "model": "fake"}


def test_without_a_model_the_brief_is_written_by_code():
    out = ai.brief("newsletter")
    assert out["source"].startswith("written by code")
    assert "99%" in out["text"]


def test_a_draft_with_an_invented_number_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", fake("We reached 87% of families."))
    out = ai.brief("newsletter")
    assert "rejected" in out["source"] and "87" not in out["text"]


def test_a_draft_with_only_real_numbers_is_kept(monkeypatch):
    monkeypatch.setattr(llm, "chat", fake("Our promise is 99% within 5 minutes."))
    assert ai.brief("newsletter")["text"].startswith("Our promise")


def test_model_plan_is_judged_by_the_simulation(monkeypatch):
    monkeypatch.setattr(llm, "chat", fake('{"changes": ["more_workers"], "reason": "x"}'))
    assert ai.propose("carrier")["verdict"] == "rejected"


def test_unknown_change_from_the_model_is_discarded(monkeypatch):
    monkeypatch.setattr(llm, "chat", fake('{"changes": ["drop_database"], "reason": "x"}'))
    assert ai.propose("carrier")["ok"] is False
