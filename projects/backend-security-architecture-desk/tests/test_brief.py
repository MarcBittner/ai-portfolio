from bsad import brief, design, engine, llm
from bsad.catalogue import BY_APP


def test_number_validator():
    assert brief.valid("Two critical gaps: hold the launch.", brief.numbers("held on 3 checks"))
    assert brief.valid("Close the open gaps now.", set())
    assert not brief.valid("Exposure is 250 today.", {"125"})
    assert not brief.valid("", set())


def test_notes_without_gateway_are_rules_written(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    review = design.review(design.SAMPLES["withdrawal_v2"]["facts"])
    d = brief.design_note("Withdrawal approvals v2", review, True, "v1")
    assert d["source"] == "rules-written note (no model configured)"
    assert "hold" in d["text"].lower() and "verdict" in d["text"].lower()
    r = brief.register_note(BY_APP["chain-indexer"], engine.register("chain-indexer"), True, "v1")
    assert r["source"] == "rules-written note (no model configured)"
    assert "Chain indexer" in r["text"] and "open" in r["text"]


def test_model_reply_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Exposure is 999, hold the launch.", "hosted", "free hosted model"))
    review = design.review(design.SAMPLES["withdrawal_v2"]["facts"])
    d = brief.design_note("Withdrawal approvals v2", review, True, "v1")
    assert d["source"] == "rules-written note (model reply rejected)"
    assert "999" not in d["text"]


def test_model_reply_with_facts_only_is_kept_and_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "enabled", lambda: True)
    review = design.review(design.SAMPLES["withdrawal_v2"]["facts"])
    said = "Hold the launch: the signing key sits in an environment variable and authorization is role-only."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(said, "fallback", "provider wording"))
    d = brief.design_note("Withdrawal approvals v2", review, True, "v1")
    assert d["text"] == said and d["source"] == "shared CPU model (short answers)"


def test_hosted_and_limit_labels(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "enabled", lambda: True)
    review = design.review(design.SAMPLES["webhook_hardened"]["facts"])
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Ship: the design has no open findings.", "hosted", "free hosted model (test)"))
    d = brief.design_note("Partner webhook dispatcher", review, True, "v1")
    assert d["source"] == "free hosted model (test)" and d["text"].startswith("Ship")

    def busy(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", busy)
    d2 = brief.design_note("Partner webhook dispatcher", review, True, "v1")
    assert d2["source"] == "rules-written note (model limit reached)"


def test_model_switch_off_skips_the_model(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "enabled", lambda: True)

    def boom(*a, **k):
        raise AssertionError("model must not be called")

    monkeypatch.setattr(llm, "chat", boom)
    review = design.review(design.SAMPLES["indexer_v2"]["facts"])
    d = brief.design_note("Deposit indexer v2", review, False, "v1")
    assert d["source"] == "rules-written note (no model configured)"
