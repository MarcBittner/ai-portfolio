import json

from actp import llm, plan
from actp.samples import SAMPLES


def fake(monkeypatch, reply, tier="fallback"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda s, p, v, n: (reply, tier, "shared tier"))


def test_merge_questions_accepts_only_grounded_new_questions():
    text = "A recorded call plays a consent message before recording starts"
    proposal = {"questions": [
        {"owner": "Product", "question": "What should happen if the caller declines consent?", "quote": "plays a consent message"},
        {"owner": "Billing", "question": "Who pays?", "quote": "recorded call"},
        {"owner": "Engineering", "question": "What does the 500 error return?", "quote": "consent message"},
        {"owner": "Product", "question": "What happens when the recording fails?", "quote": "audio tape"},
        {"owner": "Product", "question": "Is the message shown?", "quote": "consent message"},
    ]}
    accepted, rejected = llm.merge_questions(proposal, text, [])
    assert [q["question"] for q in accepted] == ["What should happen if the caller declines consent?", "Is the message shown?"]
    whys = " | ".join(r["why"] for r in rejected)
    assert "Product or Engineering" in whys and "not in the scope" in whys and "number that is not in the quote" in whys


def test_merge_questions_skips_duplicates_of_rule_questions():
    text = "A recorded call plays a consent message"
    accepted, rejected = llm.merge_questions(
        {"questions": [{"owner": "Product", "question": "Is it clear?", "quote": "consent message"}]},
        text, ["Is it clear?"])
    assert accepted == [] and rejected and "already asked" in rejected[0]["why"]


def test_invalid_json_falls_back_with_label(monkeypatch):
    fake(monkeypatch, "I think the criteria are vague!")
    r = plan.clarify(SAMPLES[2]["text"])
    assert r["extra_questions"] == [] and r["model"]["ran"] is False
    assert "not valid JSON" in r["model"]["label"]


def test_clarify_attaches_model_question_to_story(monkeypatch):
    fake(monkeypatch, json.dumps({"questions": [
        {"owner": "Product", "question": "What should happen when the consent message is skipped?",
         "quote": "plays a consent message"}]}))
    r = plan.clarify(SAMPLES[2]["text"])
    assert r["extra_questions"][0]["sid"] == "S2"
    assert r["extra_questions"][0]["owner"] == "Product"
    assert r["summary"]["tier"] == "fallback" and r["summary"]["grounded"] is True


def test_narration_rejects_number_not_in_facts(monkeypatch):
    fake(monkeypatch, "We cover 99 of 100 stories and defer one.")
    r = plan.clarify(SAMPLES[2]["text"])
    assert r["summary"]["grounded"] is False and "rejected" in r["summary"]["label"]
    assert "covers 3 of 5 stories" in r["summary"]["text"]


def test_narration_accepts_grounded_reply(monkeypatch):
    fake(monkeypatch, "With 7 test hours the plan covers 3 of 5 stories and defers S3 and S5.")
    r = plan.clarify(SAMPLES[2]["text"])
    assert r["summary"]["grounded"] is True and r["summary"]["text"].startswith("With 7 test hours")


def test_offline_tier_is_not_used(monkeypatch):
    fake(monkeypatch, "{}", tier="offline")
    r = plan.clarify(SAMPLES[0]["text"])
    assert r["model"]["ran"] is False and r["summary"]["tier"] == "offline"
