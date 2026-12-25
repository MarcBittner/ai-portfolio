import httpx
import pytest

from gatedesk import reader
from gatedesk.reader import check_claims, read, read_by_rules

GOOD = ("28 of the 52 target case processors work with it every week. Intake fell from 46 minutes to 27 minutes on "
        "310 cases. The head of case processing signed for the benefit. Calls run through the gateway.")


def test_rules_read_a_plain_update():
    r = read_by_rules(GOOD)
    assert r.evidence == dict(owner_signed=True, active_users=28, target_users=52, before=46, after=27, cases=310,
                              on_gateway=True)
    assert r.quotes["works"] == "Intake fell from 46 minutes to 27 minutes on 310 cases."


@pytest.mark.parametrize("text", [
    "The process owner has not signed for the benefit yet.",
    "The head of legal will sign for the benefit next month.",
    "No process owner has signed for the benefit.",
    "We expect the head of legal signed off by May.",
    "The process owner hasn't signed for the benefit.",
])
def test_a_signature_that_is_not_there_is_not_read_as_one(text):
    assert read_by_rules(text).evidence.get("owner_signed") is not True


def test_volunteers_are_not_the_target_group():
    r = read_by_rules("22 of the 24 volunteers use it every week.")
    assert "active_users" not in r.evidence
    assert any("target" in d for d in r.dropped)


def test_opinions_prove_nothing():
    r = read_by_rules("Everyone loves it and 95% say they would miss it.")
    assert r.evidence == {}


def test_two_results_that_disagree_are_not_guessed():
    r = read_by_rules("Time fell from 10 hours to 6 hours on 50 cases. Time fell from 10 hours to 9 hours on 80 cases.")
    assert "before" not in r.evidence
    assert any("two" in d.lower() for d in r.dropped)


def test_units_that_differ_are_not_compared():
    r = read_by_rules("Time fell from 3 weeks to 4 days on 50 cases.")
    assert "before" not in r.evidence


def test_a_part_of_the_calls_past_the_gateway_is_not_all_calls():
    assert read_by_rules("Most calls go through the gateway, except the translation step.").evidence["on_gateway"] is False


def claims(**k):
    base = {
        "owner": {"signed": True, "quote": "The head of case processing signed for the benefit."},
        "used": {"active": 28, "target": 52, "quote": "28 of the 52 target case processors work with it every week."},
        "works": {"before": 46, "after": 27, "cases": 310,
                  "quote": "Intake fell from 46 minutes to 27 minutes on 310 cases."},
        "gateway": {"all_calls": True, "quote": "Calls run through the gateway."},
    }
    return base | k


def test_a_true_reading_passes_the_check():
    assert len(check_claims(claims(), GOOD).evidence) == 7


@pytest.mark.parametrize("bad, lost", [
    ({"used": {"active": 48, "target": 52, "quote": "28 of the 52 target case processors work with it every week."}}, "active_users"),
    ({"owner": {"signed": True, "quote": "The process owner signed everything."}}, "owner_signed"),
    ({"works": {"before": 27, "after": 46, "cases": 310, "quote": "Intake fell from 46 minutes to 27 minutes on 310 cases."}}, "before"),
    ({"works": {"before": 46, "after": 27, "cases": 3100, "quote": "Intake fell from 46 minutes to 27 minutes on 310 cases."}}, "cases"),
    ({"gateway": {"all_calls": True, "quote": "The head of case processing signed for the benefit."}}, "on_gateway"),
    ({"gateway": "yes"}, "on_gateway"),
    ({"used": {"active": True, "target": None, "quote": 5}}, "active_users"),
])
def test_what_the_model_says_is_dropped_when_the_update_does_not_say_it(bad, lost):
    r = check_claims(claims(**bad), GOOD)
    assert lost not in r.evidence
    assert r.dropped


def test_a_model_cannot_sign_for_an_owner_who_did_not():
    text = "The head of legal has not signed for the benefit."
    r = check_claims({"owner": {"signed": True, "quote": text}}, text)
    assert "owner_signed" not in r.evidence


def test_a_quote_cannot_cut_off_the_no():
    text = "We cannot say that the head of legal signed for the benefit."
    r = check_claims({"owner": {"signed": True, "quote": "the head of legal signed for the benefit."}}, text)
    assert "owner_signed" not in r.evidence


class Reply:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def test_model_and_rules_say_which_one_answered(monkeypatch):
    import json

    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = read(GOOD)
    assert r.source == "rules" and "no model" in r.note.lower()
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    content = "```json\n" + json.dumps(claims()) + "\n```"
    monkeypatch.setattr(reader.httpx, "post", lambda *a, **k: Reply({"choices": [{"message": {"content": content}}]}))
    assert read(GOOD).source == "model"

    def dead(*a, **k):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(reader.httpx, "post", dead)
    r = read(GOOD)
    assert r.source == "rules" and "did not answer" in r.note
    for junk in ({"choices": []}, {"choices": [{"message": {"content": "sorry"}}]}, [], {"choices": [{"message": {"content": "[1]"}}]}):
        monkeypatch.setattr(reader.httpx, "post", lambda *a, j=junk, **k: Reply(j))
        assert read(GOOD).source == "rules"


@pytest.mark.parametrize("text", [
    "The head of medical writing refused to say who signed for the benefit.",
    "The head of legal declined, although finance approved the benefit.",
    "The project lead signed up 40 people for the pilot.",
    "The project lead signed for the benefit.",
    "The process owner approved the budget.",
    "We expect drafts to go from 18 days to 11 days on 41 reports.",
    "Drafts should fall from 18 days to 11 days on 41 reports.",
    "Drafts did not go from 18 days to 11 days on 41 reports.",
    "In a simulation drafts went from 18 days to 11 days on 41 reports.",
    "Drafts went from 18 days to 11 days on 41 reports if we leave out the hard ones.",
    "90 of the 140 target writers stopped using it last week.",
    "90 of the 140 target writers will use it every week by June.",
    "Fewer than 90 of the 140 target writers used it last week.",
    "None of the calls go through the gateway.",
    "We never use the gateway.",
    "Half of our calls go through the gateway.",
    "60% of calls go through the gateway.",
    "Only the test calls go through the gateway.",
    "The gateway is down.",
    "The gateway team said hello.",
])
def test_a_hope_a_refusal_or_a_part_is_no_proof(text):
    e = read_by_rules(text).evidence
    assert e.get("owner_signed") is not True and e.get("on_gateway") is not True
    assert not {"before", "active_users"} & set(e)
    claims = {"owner": {"signed": True, "quote": text}, "gateway": {"all_calls": True, "quote": text},
              "used": {"active": 90, "target": 140, "quote": text}, "works": {"before": 18, "after": 11, "cases": 41, "quote": text}}
    e = check_claims(claims, text).evidence
    assert e == {}


@pytest.mark.parametrize("text, key, value", [
    ("The process owner has accepted the benefit target.", "owner_signed", True),
    ("90 of the 140 target writers used it at least once last week.", "active_users", 90),
    ("Review went from 9 hours to 8 hours on 84 contracts, and we expect more after the next model.", "after", 8),
    ("On 41 reports, drafts went from 18 days to 11 days.", "cases", 41),
    ("We use the gateway for all calls without exception.", "on_gateway", True),
    ("25 of the 30 volunteers use it every week. 90 of the 140 target writers use it every week.", "active_users", 90),
])
def test_other_plain_wordings_are_read(text, key, value):
    assert read_by_rules(text).evidence.get(key) == value


@pytest.mark.parametrize("text", [
    "In 2025 drafts went from 18 days to 11 days.", "Drafts went from 18 days to 11 days in 35 weeks.",
])
def test_a_year_or_a_time_span_is_not_a_number_of_cases(text):
    assert "cases" not in read_by_rules(text).evidence


def test_two_counts_of_users_that_disagree_are_not_guessed():
    r = read_by_rules("34 of the 140 target writers used it last week. 90 of the 140 target writers use it weekly.")
    assert "active_users" not in r.evidence and r.dropped
