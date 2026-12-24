import json

import httpx
import pytest

from rollout import note, sample
from rollout.main import SAMPLE
from rollout.rules import Rules, review, suggest_loans

FACTS = {"teams": {
    "Billing": {"action": "narrow", "words": "Narrow Billing from whole team to half the team: 7.1 points.", "gap": 7.1,
                "numbers": [7.1, 14]},
    "Mobile": {"action": "hold", "words": "Hold Mobile at pilot group: too few changes.", "gap": None, "numbers": [30]}},
    "org_numbers": [2, 34], "opening": "Merged changes are up 34%.", "ask": "Agree the 2 calls."}
GOOD = {"opening": "Output is up 34%.", "ask": "Please agree the two calls.", "teams": {
    "Billing": "Narrow Billing: like for like it fails 7.1 points more often.",
    "Mobile": "Hold Mobile until 30 changes can be compared."}}


def tweak(**teams):
    return {**GOOD, "teams": {**GOOD["teams"], **teams}}


def test_a_faithful_draft_passes():
    assert note.problems(GOOD, FACTS) == []


@pytest.mark.parametrize("draft,words", [
    (tweak(Billing="Narrow Billing: it fails 9 points more often."), "9"),
    (tweak(Billing="Widen Billing, 7.1 points."), "Billing"),
    (tweak(Billing="Narrow Billing, though it is safer by 7.1 points."), "safer"),
    (tweak(Billing="Narrow Billing: failures doubled."), "doubled"),
    (tweak(Billing="Narrow Billing: it fails fifteen points more often."), "15"),
    (tweak(Billing="Narrow Billing: it fails twenty-five points more often."), "25"),
    (tweak(Billing="Narrow Billing: it fails 14 points more often."), "14 points more"),
    (tweak(Billing="Narrow Billing: it fails fourteen points more often."), "14 points more"),
    (tweak(Billing="Narrow Billing: half of its changes fail more often."), "half"),
    (tweak(Billing="Narrow Billing: a hundred changes failed."), "hundred"),
    (tweak(Billing="Narrow Billing: it fails 7.1 points less often."), "less"),
    (tweak(Mobile="Hold Mobile: it fails far more often."), "more"),
    (tweak(Mobile="Mobile needs 30 changes."), "Mobile"),
    ({**GOOD, "teams": {"Billing": GOOD["teams"]["Billing"]}}, "Mobile"),
    ({**GOOD, "opening": "Output is up 50%."}, "50"),
    ({"text": "hello"}, "shape"), ([], "shape")])
def test_drafts_that_misreport_are_refused(draft, words):
    assert words in " ".join(note.problems(draft, FACTS))


def gateway(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def reply(content):
    return lambda request: httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_without_a_gateway_the_rules_write_it(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = note.write(FACTS)
    assert n["source"] == "rules" and "Narrow Billing" in n["text"] and "34%" in n["text"]


@pytest.mark.parametrize("handler,source,words", [
    (reply(json.dumps(GOOD)), "model", ""),
    (reply("```json\n" + json.dumps(GOOD) + "\n```"), "model", ""),
    (reply(json.dumps(tweak(Billing="Widen Billing."))), "rules", "Billing"),
    (reply("sorry"), "rules", "not JSON"),
    (lambda r: httpx.Response(503), "rules", "did not answer")])
def test_model_answers_and_failures(monkeypatch, handler, source, words):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    n = note.write(FACTS, client=gateway(handler))
    assert n["source"] == source and words in n["why"]


def test_a_dead_gateway_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")

    def dead(request):
        raise httpx.ConnectError("refused")
    assert note.write(FACTS, client=gateway(dead))["source"] == "rules"


@pytest.mark.parametrize("lend", [True, False])
def test_the_rules_own_wording_passes_the_same_check(lend):
    loans = suggest_loans(*SAMPLE, sample.SCOPES, Rules(), sample.AS_OF) if lend else []
    known = note.facts(review(*SAMPLE, sample.SCOPES, Rules(), loans, sample.AS_OF), {})
    draft = {"opening": known["opening"], "ask": known["ask"], "teams": {t: f["words"] for t, f in known["teams"].items()}}
    assert bool(loans) == lend and note.problems(draft, known) == []


def test_the_name_of_a_scope_is_not_a_figure():
    assert note.problems(tweak(Billing="Narrow Billing to half the team."), FACTS) == []
