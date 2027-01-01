"""The three made-up releases, read from the real Inspect logs."""
from releasecheck.release import check
from releasecheck.rule import Rule
from releasecheck.sentence import say


def by_key(result):
    return {r["key"]: r for r in result["releases"]}


def test_one_release_is_stopped_though_its_total_rose():
    result = check()
    r = by_key(result)
    assert [k for k, v in r.items() if v["decision"] == "stop"] == ["claims"]
    assert (r["claims"]["old_score"], r["claims"]["new_score"]) == (85, 88)
    shown = r["claims"]["shown"]
    assert shown["client"] == "dangerous goods desk" and shown["new"] != shown["client"]
    assert shown["old"] == shown["client"]


def test_the_release_that_looks_worse_is_let_go_as_chance():
    parts = by_key(check())["parts"]
    assert parts["decision"] == "release" and parts["old_score"] - parts["new_score"] == 2
    assert (parts["worse"], parts["better"]) == (2, 1)
    assert "chance" in parts["reason"]


def test_the_graders_tone_score_is_not_used_and_its_facts_score_is():
    marks = {m["name"]: m for m in by_key(check())["letters"]["grader"]}
    assert marks["facts"]["used"] and not marks["tone"]["used"]
    assert marks["tone"]["total"] == 40


def test_the_clients_own_rule_moves_the_decision_and_its_reason():
    loose = check({"claims": Rule(may_break=20, never=None)})
    assert by_key(loose)["claims"]["decision"] == "release"
    strict = check({"parts": Rule(may_break=1, never=None)})
    assert by_key(strict)["parts"]["decision"] == "stop"
    assert by_key(check())["claims"]["decision"] == "stop"  # one visitor's rule is not kept


def test_the_stuck_case_fails_four_runs_while_other_parts_changed():
    stuck = check()["stuck"]
    assert (stuck["key"], stuck["case"], stuck["runs"]) == ("claims", 41, 4)
    assert stuck["changed"] == ["Reply format", "Money", "Dangerous goods", "Late notice"]
    assert "case 41" in stuck["sentence"]


def test_without_a_gateway_the_rule_sentence_is_used(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert say("Sit down with the team on case 41.", 41) == ("Sit down with the team on case 41.", "rule")


def test_a_model_sentence_is_checked_and_a_failing_one_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    plain = "Sit down with the team on case 41."
    assert say(plain, 41) == (plain, "rule, the model did not answer")
    assert say(plain, 41, chat=lambda _: "Pair with them on case 41, the depot rule.")[1] == "model"
    assert say(plain, 41, chat=lambda _: "The engineer on case 7 is too slow.") == (plain, "rule, the model's sentence failed the check")
