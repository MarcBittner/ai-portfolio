from speedcheck.note import release_note

FACTS = {"release": False, "reason": "1 answer now states a figure", "right_before": 40, "right_after": 39,
         "worse": ["28"]}


def test_rule_text_without_a_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    note = release_note(FACTS)
    assert note["by"] == "rule" and note["text"].startswith("Do not release")


def test_a_model_note_that_matches_the_facts_is_shown():
    good = "Do not release: right answers fell from 40 to 39 and question 28 got worse."
    assert release_note(FACTS, chat=lambda system, prompt: good) == {"text": good, "by": "model"}


def test_a_model_note_that_contradicts_or_invents_is_replaced():
    for bad in ("Release it, all is well.", "Do not release: 12 questions got worse.", "Do not release. " * 40):
        assert release_note(FACTS, chat=lambda system, prompt, text=bad: text)["by"] == "rule"


def test_a_gateway_that_fails_gives_the_rule_text():
    def down(system, prompt):
        raise OSError("timed out")

    assert release_note(FACTS, chat=down)["by"] == "rule"
