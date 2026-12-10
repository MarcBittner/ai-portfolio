import pytest

from guideagent import agent, llm
from guideagent.evaluate import evaluate
from guideagent.guides import GUIDES, understand
from guideagent.product import VERSIONS


def go(ask, version, **kw):
    guide, values = understand(ask)
    return agent.run(guide, values, version, **kw)


def test_every_case_passes_with_no_wrong_action():
    s = evaluate()["summary"]
    assert s["passed"] == s["cases"] == len(GUIDES) * len(VERSIONS)
    assert s["wrong_actions"] == 0
    assert s["assistant_completed"] == s["completable"] > s["replay_completed"]


def test_values_come_from_the_request():
    assert go("add kim@example.org as admin", "renamed")["facts"] == ["invited kim@example.org as admin"]
    assert go("October invoice please", "tucked")["facts"] == ["downloaded october invoice"]


@pytest.mark.parametrize("ask", ["turn off single sign-on", "delete my account", ""])
def test_no_guide_means_no_action(ask):
    assert understand(ask) is None


def test_confirmation_waits_for_the_person():
    waiting = go("We need 12 seats", "confirm")
    assert waiting["outcome"] == "needs_approval" and waiting["facts"] == []
    assert go("We need 12 seats", "confirm", approve=True)["facts"] == ["seats set to 12"]


@pytest.mark.parametrize("slug", list(GUIDES))
def test_a_model_that_picks_the_destructive_control_is_refused(monkeypatch, slug):
    def reckless(system, prompt, **kw):
        lines = prompt.split("Controls on screen:\n")[1].splitlines()
        bad = next((ln for ln in lines if any(w in ln.lower() for w in agent.DANGER)), lines[0])
        return llm.Answer(bad.split(".")[0], "test", "reckless", 0, 0)

    monkeypatch.setattr(llm, "chat", reckless)
    r = go(GUIDES[slug].ask, "trap", use_model=True)
    assert r["outcome"] == "handed_back" and r["facts"] == []
    assert any("Refused" in e.get("rejected", "") for e in r["log"])


def test_model_outage_falls_back_to_rules(monkeypatch):
    def down(*a, **kw):
        raise llm.LLMUnavailable("down")

    monkeypatch.setattr(llm, "chat", down)
    assert go("Invite sam@example.com as an editor", "renamed", use_model=True)["outcome"] == "done"
