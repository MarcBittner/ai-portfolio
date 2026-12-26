import json

import httpx
import pytest
from test_check import DRAFT, T

from csrcheck import ai
from csrcheck.check import check


def no_model(system, prompt):
    raise ai.NoModel("no model is connected")


def test_repair_without_a_model_leaves_nothing_wrong():
    r = ai.repair(T, DRAFT, 0.05, no_model)
    left = check(T, r["text"])
    assert (left["count"]["wrong"], left["left_out"]) == (0, [])
    assert [s["text"] for s in left["sentences"] if s["level"] != "ok"] == ["Most cases of nausea were mild."]
    assert {c["by"] for c in r["changes"]} == {"rules"}
    assert r["why"] == "no model is connected"
    assert next(c for c in r["changes"] if "safe and well" in c["before"])["after"] == ""


def test_a_sound_answer_is_used_and_a_false_one_is_refused():
    asked = []

    def chat(system, prompt):
        asked.append(prompt)
        return "Sure:\n" + json.dumps({"0": "Nausea was reported by 26 patients (21.7%) on 100 mg.", "1": "Headache was reported by 99% on 100 mg."}), "m"

    r = ai.repair(T, "Nausea was reported by 27 patients on 100 mg. Headache was reported by 12.0% on 100 mg.", 0.05, chat)
    a, b = r["changes"]
    assert (a["by"], a["refused"]) == ("model", "")
    assert (b["by"], b["refused"]) == ("rules", "Headache was reported by 99% on 100 mg.")
    assert len(asked) == 2
    assert "Sentence 0" not in asked[1]


@pytest.mark.parametrize("answer", ["", "not json", "[1,2]", '{"0": 5}', '{"0": ""}', '{"0": "All good."}', '{"0": "Headache was reported by 10.8% on 100 mg."}'])
def test_an_answer_that_dodges_the_result_is_not_used(answer):
    r = ai.repair(T, "Nausea was reported by 27 patients on 100 mg.", 0.05, lambda s, p: (answer, "m"))
    assert r["changes"][0]["by"] == "rules"
    assert "26 of 120 patients (21.7%)" in r["text"]


def test_a_doubtful_sentence_is_left_for_a_person():
    text = "Nausea on 100 mg was mostly mild."
    assert ai.repair(T, text, 0.05, no_model)["text"].startswith(text)


@pytest.mark.parametrize("reply", [httpx.Response(500), httpx.Response(200, text="<html>"), httpx.Response(200, json={"choices": []}), httpx.Response(200, json=[]), None])
def test_a_broken_gateway_falls_back_to_the_rules(monkeypatch, reply):
    def post(url, **_):
        if reply is None:
            raise httpx.ConnectTimeout("x")
        reply.request = httpx.Request("POST", url)
        return reply

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gone.invalid")
    monkeypatch.setattr(ai.httpx, "post", post)
    r = ai.draft(T, 0.05)
    assert (r["by"], r["why"]) == ("rules", "the model did not answer")
    assert check(T, r["text"])["ready"]


def test_the_model_has_a_share_of_calls(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x.invalid/v1")
    seen = []

    def post(url, **k):
        seen.append(url)
        return httpx.Response(200, json={"choices": [{"message": {"content": "x" * 50}}]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(ai.httpx, "post", post)
    ai._recent.clear()
    for _ in range(ai.CALLS):
        assert ai.draft(T, 0.05)["by"] == "model"
    assert ai.draft(T, 0.05)["why"] == "the model has had its share of calls for now"
    assert seen[0] == "http://x.invalid/v1/chat/completions"
    ai._recent.clear()
