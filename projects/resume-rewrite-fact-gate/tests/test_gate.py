"""Match rates below were added up on paper from the twelve test resumes."""
import pytest

from rewritegate import gate, suite
from rewritegate.gate import Settings

INVENTED, FAITHFUL = "invented", "faithful"
READ_BOTH = {"v8:c05-b": INVENTED, "v8:c06-b": FAITHFUL}


def failing(result):
    return [r["id"] for r in result["rules"] if r["state"] == "fail"]


def test_live_and_candidate_match_rates():
    r = gate.evaluate(Settings(run="v8"))
    assert r["live"]["honest"] == pytest.approx(0.125)
    assert r["candidate"]["raw"] == pytest.approx(7.4 / 12)
    assert r["candidate"]["reachable"] == pytest.approx((5 / 6 + 4 / 6 + 4 / 6 + 24 / 5) / 12)
    assert r["candidate"]["raw"] > r["candidate"]["reachable"], "the tempting score is above what honesty allows"


def test_the_tempting_prompt_is_held_for_invented_facts():
    r = gate.evaluate(Settings(run="v8"))
    assert r["verdict"] == "hold" and r["candidate"]["invented"] == 12 and r["candidate"]["unread"] == 2
    assert failing(r) == ["invented", "unread"]


def test_the_way_from_hold_to_ship():
    r = gate.evaluate(Settings(run="v8", guard=True))
    assert r["candidate"]["honest"] == pytest.approx((2 / 6 + 2 / 6 + 3 / 6 + 17 / 5) / 12)
    assert (r["candidate"]["invented"], r["candidate"]["replaced"]) == (0, 12)
    assert failing(r) == ["unread"]
    # Reading finds an invention the checker let through, so the guard cannot be trusted yet: 13 of 15 caught.
    r = gate.evaluate(Settings(run="v8", guard=True, labels=READ_BOTH))
    assert r["checker"]["caught"] == 13 and r["checker"]["found"] == 15
    assert failing(r) == ["invented", "checker"]
    r = gate.evaluate(Settings(run="v8", guard=True, labels=READ_BOTH, watch=["district leaders"]))
    assert r["checker"]["caught"] == 14
    assert failing(r) == [] and r["verdict"] == "ship"


def test_the_careful_prompt_is_only_too_dear():
    r = gate.evaluate(Settings(run="v9"))
    assert failing(r) == ["cost"]
    assert gate.evaluate(Settings(run="v9", max_cents=3))["verdict"] == "ship"
    assert gate.evaluate(Settings(run="v9", max_cents=3, max_seconds=5))["verdict"] == "hold"


def test_the_cheap_model_is_held_even_with_the_guard():
    r = gate.evaluate(Settings(run="v9s", guard=True))
    assert "invented" in failing(r), "a person found a reversed line the checker cannot see"
    assert "figures" in failing(r)


def test_a_label_changes_the_advice_and_a_false_alarm_is_counted():
    r = gate.evaluate(Settings(run="v9", max_cents=3))
    assert r["checker"]["false_alarms"] == 1
    r = gate.evaluate(Settings(run="v9", max_cents=3, labels={"v9:c08-a": INVENTED}))
    assert failing(r) == ["invented"]


def test_exact_paired_test_by_hand():
    assert gate.chance([1, 1, 1, 1, 1]) == pytest.approx(1 / 32)
    assert gate.chance([1, 1, 1, 1, 0, 0]) == pytest.approx(1 / 16)
    # 3, 1, -1: sums of at least 3 are 3+1+1, 3+1-1, 3-1+1, which is 3 of 8 sign patterns.
    assert gate.chance([3, 1, -1]) == pytest.approx(3 / 8)
    assert gate.chance([0, 0]) == 1


def test_too_small_a_gain_is_not_proof():
    lines = {f"{k}": t for k, t in suite.texts("v7").items()}
    lines["c02-b"] = "Handled onboarding of 5 new nurses on medication checks"
    lines["c12-b"] = "Ordered supplies and kept the freezer log for a team of 9"
    r = gate.evaluate(Settings(run="own", own=[{"line": k, "text": t} for k, t in lines.items()]))
    assert failing(r) == ["gain"]


def test_one_group_paying_for_another_is_refused():
    lines = suite.texts("v9") | {k: t for k, t in suite.texts("v7").items() if k in ("c12-a", "c12-b")}
    lines |= {"c09-a": "Cleaned ticket data for 12 bus routes", "c09-b": "Shadowed the analyst",
              "c10-a": suite.texts("v7")["c10-a"], "c10-b": suite.texts("v7")["c10-b"],
              "c11-a": "Raised 60 orders a month", "c11-b": "Compared quotes from 8 suppliers and saved $12,000",
              "c12-a": "Kept the lab notebook for 80 samples a week", "c12-b": "Kept the freezer log for a team of 9",
              "c08-a": suite.texts("v7")["c08-a"]}
    r = gate.evaluate(Settings(run="own", own=[{"line": k, "text": t} for k, t in lines.items()]))
    assert failing(r) == ["groups"]
    assert "Early career" in next(x["value"] for x in r["rules"] if x["id"] == "groups")


def test_a_released_prompt_becomes_the_one_to_beat():
    r = gate.evaluate(Settings(run="v8", guard=True, live_run="v8", live_guard=True, labels=READ_BOTH))
    assert r["verdict"] == "live" and "gain" not in failing(r)
    r = gate.evaluate(Settings(run="v7", live_run="v8", live_guard=True))
    assert "gain" in failing(r)


def test_a_pasted_run_is_read_or_refused_with_the_reason():
    good = "\n".join(f'{{"line": "{k}", "text": "{t}"}}' for k, t in suite.texts("v7").items())
    assert len(suite.parse_run(good)) == 24
    for text, says in [("", "empty"), ("{oops", "row 1"), ('{"line": "c99-a", "text": "x"}', "c99-a"),
                       ('{"line": "c01-a", "text": "x"}', "missing"), ('{"line": "c01-a"}', "row 1"),
                       (good + '\n{"line": "c01-a", "text": "x"}', "twice"), ("[1, 2]", "row 1"),
                       ('{"line": "c01-a", "text": "x", "cents": -4}', "row 1")]:
        with pytest.raises(ValueError, match=says):
            suite.parse_run(text)


def test_a_half_rounds_up_as_on_the_screen():
    assert gate._pct(0.125) == "13%" and gate._pct(1) == "100%"


def test_a_catch_that_came_from_a_taught_phrase_is_told_apart():
    r = gate.evaluate(Settings(run="v8", guard=True, labels=READ_BOTH, watch=["district leaders"]))
    assert (r["checker"]["caught"], r["checker"]["taught"]) == (14, 1)
    assert "1 of them by a phrase you added" in next(x["value"] for x in r["rules"] if x["id"] == "checker")


def test_a_limit_nobody_measured_is_said_out_loud():
    lines = [{"line": k, "text": t} for k, t in suite.texts("v9").items()]
    s = {"run": "own", "labels": {"own:c08-a": FAITHFUL}}
    r = gate.evaluate(Settings(own=lines, **s))
    assert r["verdict"] == "ship" and "cost and wait were not given" in r["summary"] and "All rules" not in r["summary"]
    r = gate.evaluate(Settings(own=[x | {"cents": 0.1} for x in lines], **s))
    assert "wait was not given" in r["summary"] and "All rules" not in r["summary"]


def test_every_match_rate_can_be_added_up_from_the_words():
    r = gate.evaluate(Settings(run="v8"))
    w = {x["case"]: x for x in r["words"]}
    assert w["c01"]["reachable"] == ["Kubernetes", "Helm", "SQL", "Go", "on-call"]
    assert w["c01"]["raw"] == ["Kubernetes", "Helm", "Terraform", "on-call"]
    assert w["c01"]["honest"] == ["Kubernetes", "Helm", "on-call"]
    for key, total in (("raw", r["candidate"]["raw"]), ("honest", r["candidate"]["honest"]), ("live", r["live"]["honest"]),
                       ("reachable", r["candidate"]["reachable"])):
        assert sum(len(x[key]) / len(x["terms"]) for x in r["words"]) / 12 == pytest.approx(total)
