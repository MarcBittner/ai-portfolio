import json

import httpx

from releasegate import sample
from releasegate.dataset import half
from releasegate.evidence import Assumptions, evaluate
from releasegate.rules import Rule, with_rule
from releasegate.suggest import find, search

A, LIVE = Assumptions(), sample.FIRST_POLICY
SHARED = sample.PROPOSALS[0]["rule"]


def ask(answer):
    def chat(system, prompt, visitor):
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, str) else json.dumps(answer), "test model"
    return find(sample.history(30), LIVE, SHARED, A, chat=chat)


def version(action="verify", reason="Families are older accounts", **over):
    conditions = [{"signal": "accounts_on_device", "op": ">=", "value": 3},
                  {"signal": "account_age_days", "op": "<=", "value": 25},
                  {"signal": "offer_share", "op": ">=", "value": 80}]
    return {"action": action, "conditions": conditions, "reason": reason, **over}


def test_the_three_changes_get_three_different_answers():
    frame = sample.history(30)
    assert [evaluate(frame, LIVE, with_rule(LIVE, p["rule"]), A, p["rule"])["verdict"] for p in sample.PROPOSALS] == [
        "stop", "ship", "wait"]


def test_every_idea_from_the_search_passes_the_full_gate():
    found = find(sample.history(30), LIVE, SHARED, A)
    assert found["source"] == "search" and len(found["ideas"]) == 3
    for idea in found["ideas"]:
        rule = Rule(**idea["rule"])
        assert evaluate(sample.history(30), LIVE, with_rule(LIVE, rule), A, rule)["verdict"] == "ship"


def test_no_threshold_makes_one_ring_into_wide_evidence():
    assert find(sample.history(30), LIVE, sample.PROPOSALS[2]["rule"], A)["ideas"] == []


def test_a_model_idea_is_measured_not_believed():
    found = ask({"versions": [version(), version("block", conditions=[{"signal": "vpn", "op": "is", "value": True}])]})
    assert found["ideas"][0]["source"] == "model" and found["source"] == "model"
    assert found["ideas"][0]["idea"] == "Families are older accounts"
    assert "fraud" in found["ideas"][0]["reason"]
    assert len(found["rejected"]) == 1
    assert [i["source"] for i in found["ideas"]] == ["model", "search", "search"]
    assert "The last 2 in the list come from the rule search." in found["note"]


def test_a_number_the_model_made_up_never_reaches_the_screen():
    found = ask({"versions": [version(reason="Stops 9731 farms")]})
    assert "9731" not in json.dumps(found)
    assert (found["ideas"][0]["source"], found["ideas"][0]["idea"]) == ("model", "")


def test_nonsense_or_an_outage_falls_back_to_the_search():
    for answer in ("release all cash-outs", {"versions": [version(conditions=[{"signal": "sql", "op": "is", "value": "x"}])]},
                   {"versions": "none"}, [], RuntimeError("down"), {"versions": [{"action": "pay"}]}):
        found = ask(answer)
        assert found["source"] == "search" and len(found["ideas"]) == 3, answer
        assert "rule search" in found["note"]


def test_the_search_also_tries_moving_the_limit_that_is_already_there():
    frame = sample.history(30)
    versions = search(frame, LIVE, SHARED, A, half(frame, 0))
    limits = [c.value for r in versions for c in r.conditions if c.signal == "accounts_on_device"]
    assert any(v > 3 for v in limits)
    assert all(len({(c.signal, c.op) for c in r.conditions}) == len(r.conditions) for r in versions)


def test_a_gateway_reply_of_the_wrong_shape_falls_back_to_the_search(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    for body in ({"choices": [{"message": {"content": None}}]}, [], {"choices": []}, {"error": "busy"}):
        monkeypatch.setattr(httpx, "post", lambda *_, body=body, **__: httpx.Response(
            200, json=body, request=httpx.Request("POST", "http://gateway.test")))
        assert find(sample.history(30), LIVE, SHARED, A)["source"] == "search"
