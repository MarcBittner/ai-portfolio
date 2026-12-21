from claimsdesk import insights
from claimsdesk.data import SEED_CLAIMS


def test_rules_extract_quotes_a_sentence_from_the_note():
    claim = SEED_CLAIMS[0]
    result = insights.rules_extract(claim["note"])
    codes = {s["code"] for s in result["accepted"]}
    assert {"surgery_planned", "attorney_involved", "specialist_or_mri"} <= codes
    for signal in result["accepted"]:
        assert signal["quote"] in claim["note"]
        assert signal["source"] == "rules"


def test_validate_accepts_verbatim_quote_and_rejects_fabricated_one():
    note = "An MRI shows a disc herniation and surgery is planned for next month."
    good = '{"signals":[{"code":"surgery_planned","quote":"surgery is planned for next month"}]}'
    accepted, rejected = insights.validate_model_reply(good, note)
    assert [s["code"] for s in accepted] == ["surgery_planned"]
    assert rejected == []

    bad = '{"signals":[{"code":"surgery_planned","quote":"surgery is scheduled next week"}]}'
    accepted, rejected = insights.validate_model_reply(bad, note)
    assert accepted == []
    assert rejected[0]["reason"] == "quote does not appear verbatim in the note"


def test_validate_rejects_unknown_code_and_short_quote():
    note = "Claimant missed the first appointment and did not call for four weeks."
    raw = '{"signals":[{"code":"made_up","quote":"missed the first appointment"},{"code":"delayed_report","quote":"missed"}]}'
    accepted, rejected = insights.validate_model_reply(raw, note)
    assert accepted == []
    reasons = {r["reason"] for r in rejected}
    assert "unknown signal code" in reasons
    assert "quote too short to check" in reasons


def test_validate_handles_code_fences_and_bad_json():
    note = "No surgery expected."
    fenced = '```json\n{"signals":[{"code":"non_surgical_expected","quote":"No surgery expected"}]}\n```'
    accepted, rejected = insights.validate_model_reply(fenced, note)
    assert [s["code"] for s in accepted] == ["non_surgical_expected"]
    assert rejected == []
    accepted, rejected = insights.validate_model_reply("not json at all", note)
    assert accepted == []
    assert rejected[0]["reason"] == "reply was not valid JSON"


def test_validate_deduplicates_signal_codes():
    note = "Surgery is scheduled for next month. Surgery is scheduled by the same doctor."
    raw = (
        '{"signals":[{"code":"surgery_planned","quote":"Surgery is scheduled for next month"},'
        '{"code":"surgery_planned","quote":"Surgery is scheduled by the same doctor"}]}'
    )
    accepted, rejected = insights.validate_model_reply(raw, note)
    assert len(accepted) == 1
    assert rejected[0]["reason"] == "duplicate signal code"


def test_read_note_rules_mode_masks_pii_and_scores(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    claim = SEED_CLAIMS[0]
    result = insights.read_note(claim, mode="rules")
    assert result["mode_used"] == "rules"
    assert "555-0187" not in result["note_redacted"]
    assert "[PHONE]" in result["note_redacted"]
    assert result["risk_after"]["score"] >= result["risk_before"]["score"]


def test_read_note_uses_model_reply_and_labels_tier(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(insights, "gateway_chat", lambda system, prompt, visitor, max_tokens=220: (
        '{"signals":[{"code":"surgery_planned","quote":"surgery is planned for next month"},{"code":"attorney_involved","quote":"invented quote not in note"}]}',
        "fallback",
        "Qwen2.5-3B on CPU",
    ))
    result = insights.read_note(SEED_CLAIMS[0], mode="ai", visitor="tester")
    assert result["mode_used"] == "ai"
    assert result["tier"] == "fallback"
    assert result["tier_label"] == "Qwen2.5-3B on CPU"
    assert [s["code"] for s in result["accepted"]] == ["surgery_planned"]
    assert result["rejected"][0]["reason"] == "quote does not appear verbatim in the note"


def test_read_note_falls_back_to_rules_when_gateway_fails(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")

    def boom(*_args, **_kwargs):
        raise insights.GatewayError("unreachable", "model gateway did not answer")

    monkeypatch.setattr(insights, "gateway_chat", boom)
    result = insights.read_note(SEED_CLAIMS[0], mode="ai")
    assert result["mode_used"] == "rules"
    assert result["tier"] == "rules-fallback"
    assert "Model unavailable" in result["tier_label"]
    assert result["accepted"]
