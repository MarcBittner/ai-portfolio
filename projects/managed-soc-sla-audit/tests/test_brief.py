import pytest
from helpers import terms

from slaaudit import brief, sample
from slaaudit.review import review


def facts():
    return brief.facts(review(terms(), *sample.records()))


def test_the_plain_letter_passes_its_own_checks():
    f = facts()
    text = brief.template(f)
    assert brief.problem(text, f) == ""
    assert "MC-1134" in text and "5,700" in text and "1 January 2027" in text
    assert "They" not in text and "You stopped the clock for 7 h 30 min" in text
    assert "after 29 min" not in text, "the escalation of MC-1117 was in time, so it is not part of the claim"


@pytest.mark.parametrize("change,reason", [
    (lambda t: t.replace("MC-1148", "the server case"), "MC-1148"),
    (lambda t: t.replace("5,700", "9,900"), "9,900"),
    (lambda t: t + "\nMC-1116 was late too.", "MC-1116"),
    (lambda t: t + "\nYou lied to us.", "lied"),
    (lambda t: t + "\nMember data was read, so this is a breach.", "Legal"),
    (lambda t: t.replace("MC-1127", "MC-X").replace("MC-1148", "MC-1127").replace("MC-X", "MC-1148"), "MC-1"),
])
def test_a_draft_that_strays_from_the_audit_is_refused(change, reason):
    f = facts()
    bad = change(brief.template(f))
    assert reason in brief.problem(bad, f)
    r = brief.write(f, lambda *_: (bad, "Some model"))
    assert r["text"] == brief.template(f) and "Plain letter" in r["source"] and reason in r["note"]


def test_a_good_draft_is_used_and_a_dead_model_is_not_noticed():
    f = facts()
    good = "Dear team,\n" + brief.template(f)
    assert brief.write(f, lambda *_: (good, "Some model"))["source"] == "Some model"

    def dead(*_):
        raise TimeoutError
    assert brief.write(f, dead)["text"] == brief.template(f)


@pytest.mark.parametrize("line,figure", [
    ("- MC-1127 and MC-1150: we were told after 1 h 36 min and 7 h 57 min.", "1"),  # which figure is whose?
    ("- MC-1127: we were told after 58 min.", "58"),  # 58 is the number of cases in the month
])
def test_a_figure_on_the_wrong_case_is_refused(line, figure):
    f = facts()
    assert f"gave {figure} for MC-1127" in brief.problem(brief.template(f) + "\n" + line, f)


def test_the_note_says_whether_a_model_was_there_at_all(monkeypatch):
    from slaaudit import ai
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert brief.write(facts(), ai.gateway())["note"] == "No model is connected."
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert brief.write(facts(), ai.gateway())["note"] == "The model did not answer."
