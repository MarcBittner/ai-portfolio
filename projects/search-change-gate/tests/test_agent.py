import pytest

from searchgate import agent, gate, llm
from searchgate.changes import CHANGES

BAD = CHANGES["semantic-first"]["patch"]


def _reply(monkeypatch, text):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(text, "free", "test model"))


def _good_cite():
    return gate.review(BAD)["regressions"][0]["id"]


def test_grounded_review_is_shown(monkeypatch):
    qid = _good_cite()
    _reply(monkeypatch, f'{{"summary": "Part number lookups regressed.", "cite": ["{qid}"], "ask": "Why?"}}')
    out = agent.review(BAD, True)
    assert out["source"] == "test model" and out["rejected"] is None


@pytest.mark.parametrize("summary,cite", [
    ("Looks fine.", '["q99"]'),
    ("Recall rose 42 percent.", None),
    ("This is safe to merge.", None),
])
def test_ungrounded_review_is_rejected(monkeypatch, summary, cite):
    cite = cite or f'["{_good_cite()}"]'
    _reply(monkeypatch, f'{{"summary": "{summary}", "cite": {cite}, "ask": "Why?"}}')
    out = agent.review(BAD, True)
    assert out["rejected"] and out["source"].startswith("offline rules")


def test_model_fix_that_edits_the_gate_is_blocked(monkeypatch):
    _reply(monkeypatch, '{"patch": {"max_class_ndcg_drop": 1}, "why": "pass"}')
    out = agent.fix(BAD, True)
    assert out["attempts"][0]["verdict"] == "BLOCK"
    assert out["attempts"][-1] == {**out["attempts"][-1], "by": "offline rules", "verdict": "SHIP"}


def test_out_of_range_model_patch_is_not_measured(monkeypatch):
    _reply(monkeypatch, '{"patch": {"vector_weight": 7}}')
    out = agent.fix(BAD, True)
    assert "rejected before measuring" in out["note"] and len(out["attempts"]) == 1


@pytest.mark.parametrize("change", list(CHANGES))
def test_rule_fix_ships(change):
    assert gate.review(agent.rule_fix(CHANGES[change]["patch"]))["verdict"] == "SHIP"
