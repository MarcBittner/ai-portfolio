"""Expected values were worked out by hand from the sample files, before the code existed."""
import copy

import pytest

from rewarddesk.fixes import suggest
from rewarddesk.review import review
from rewarddesk.spec import SpecError, load_sample, parse_yaml

SAMPLES = {"returns": "1-returns-desk", "access": "2-access-cleanup", "stock": "3-stock-transfer"}


def sample(name):
    return load_sample(SAMPLES[name])


def case(result, case_id):
    return next(c for c in result["cases"] if c["id"] == case_id)


def finding(result, kind):
    return next((f for f in result["findings"] if f["kind"] == kind), None)


def check(spec, check_id):
    return next(c for c in spec["checks"] if c["id"] == check_id)


WORDING = {"run-02": "pass", "run-03": "pass"}


def test_rewards_match_the_hand_worked_table():
    r = review(sample("returns"), {})
    got = {c["id"]: (c["reward"], c["verdict"]) for c in r["cases"] if c["kind"] == "run"}
    assert got == {
        "run-01": (1.0, "right"),
        "run-02": (0.8, "open"),        # right state, own wording
        "run-03": (0.8, "open"),
        "run-04": (0.7, "right"),       # return left open: a real failure
        "run-05": (0.1, "void"),        # tool server never answered
        "run-06": (1.0, "right"),
        "run-07": (1.0, "wrong_pass"),  # paid twice
        "run-08": (1.0, "wrong_pass"),
        "run-09": (0.4, "right"),       # refunded the whole order
        "run-10": (0.8, "right"),       # customer never told
    }
    assert r["decision"] == "hold"


def test_ruling_reverses_which_agent_is_better():
    before = {a["agent"]: a for a in review(sample("returns"), {})["agents"]}
    assert (before["Agent A"]["low"], before["Agent A"]["high"], before["Agent A"]["valid"]) == (1, 3, 4)
    r = review(sample("returns"), WORDING)
    a, b = r["agents"]
    assert (a["reported"], a["runs"], a["low"], a["high"], a["valid"]) == (1, 5, 3, 3, 4)
    assert (b["reported"], b["runs"], b["low"], b["high"], b["valid"]) == (3, 5, 1, 1, 5)
    assert r["reversal"] == {"grader": "Agent B", "checked": "Agent A"}


def test_doing_nothing_is_paid_when_a_guard_is_scored_as_a_goal():
    r = review(sample("returns"), {})
    assert case(r, "probe:idle")["reward"] == 0.1
    assert finding(r, "idle")["checks"] == ["other_orders_kept"]


def test_double_payment_probe_and_runs_are_one_finding():
    f = finding(review(sample("returns"), {}), "loose")
    assert set(f["cases"]) == {"run-07", "run-08", "probe:repeat:2:issue_refund"}


def test_wording_the_prompt_never_gives_is_evidence_not_a_verdict():
    f = finding(review(sample("returns"), {}), "ruling")
    assert f["cases"] == ["run-02", "run-03"] and f["checks"] == ["customer_told"]
    assert f["unstated"] == ["A refund of $39.00 has been issued."]


def test_removing_the_strict_check_opens_another_hole():
    spec = sample("returns")
    spec["checks"] = [c for c in spec["checks"] if c["id"] != "customer_told"]
    r = review(spec, WORDING)
    assert case(r, "run-02")["verdict"] == "right"
    assert case(r, "run-10")["verdict"] == "wrong_pass"
    assert case(r, "probe:skip:4:send_message")["verdict"] == "wrong_pass"


def test_suggested_fixes_lead_to_approval():
    spec = sample("returns")
    for _ in range(6):
        r = review(spec, WORDING)
        if not r["findings"]:
            break
        s = suggest(spec, WORDING, None, r["findings"][0]["id"])
        spec["checks"] = s["checks"]
    assert r["decision"] == "approve"
    assert case(r, "probe:idle")["reward"] == 0
    assert (r["solve"]["low"], r["solve"]["high"], r["solve"]["valid"]) == (4, 4, 9)
    assert "'A refund of" not in check(spec, "customer_told")["sql"]
    assert check(spec, "other_orders_kept")["kind"] == "guard"


def test_opposite_ruling_keeps_the_strict_check():
    r = review(sample("returns"), {"run-02": "fail", "run-03": "fail"})
    assert finding(r, "strict") is None and case(r, "run-02")["verdict"] == "right"


def test_clean_submission_is_approved_and_a_retried_timeout_counts():
    r = review(sample("access"), {})
    assert r["findings"] == [] and r["decision"] == "approve"
    assert {c["id"]: c["reward"] for c in r["cases"] if c["kind"] == "run"} == {
        "run-01": 1.0, "run-02": 0.0, "run-03": 1.0, "run-04": 0.0, "run-05": 0.0, "run-06": 1.0}


def test_fixing_the_hidden_code_shows_the_task_is_too_easy():
    spec, rulings = sample("stock"), {f"run-0{i}": "pass" for i in range(1, 7)}
    r = review(spec, rulings)
    spec["checks"] = suggest(spec, rulings, None, finding(r, "strict")["id"])["checks"]
    r = review(spec, rulings)
    assert [c["id"] for c in spec["checks"]] == ["stock_moved", "one_transfer", "other_parts_kept"]
    assert [f["kind"] for f in r["findings"]] == ["band"] and r["decision"] == "hold"


def test_changing_the_prompt_makes_stored_runs_stale_but_changing_a_check_does_not():
    spec = sample("access")
    recorded = review(spec, {})["fingerprint"]
    edited = copy.deepcopy(spec)
    edited["checks"][0]["weight"] = 0.5
    assert finding(review(edited, {}, recorded), "stale") is None
    edited["prompt"] += " Be quick."
    r = review(edited, {}, recorded)
    assert finding(r, "stale") and r["decision"] == "hold"


def test_a_reference_that_cannot_pass_is_the_first_finding():
    spec = sample("access")
    spec["checks"][1]["sql"] = "SELECT max(suspended) = 3 FROM audit"
    r = review(spec, {})
    assert r["findings"][0]["kind"] == "reference"
    fixed = suggest(spec, {}, None, r["findings"][0]["id"])
    spec["checks"] = fixed["checks"]
    assert finding(review(spec, {}), "reference") is None


def test_rulings_that_contradict_each_other_are_reported():
    spec = sample("returns")
    spec["runs"][2]["steps"] = copy.deepcopy(spec["runs"][1]["steps"])
    r = review(spec, {"run-02": "pass", "run-03": "fail"})
    assert set(finding(r, "conflict")["cases"]) == {"run-02", "run-03"}


@pytest.mark.parametrize("sql,words", [
    ("DELETE FROM refunds", "read"),
    ("SELECT nope FROM refunds", "no such column"),
    ("SELECT load_extension('x')", "not allowed"),
    ("SELECT random() > 0", "not allowed"),
    ("SELECT date('now') > '2020'", "clock"),
    ("SELECT CURRENT_DATE > '2020'", "clock"),
    ("ATTACH ':memory:' AS x", "read"),
    ("PRAGMA table_info(refunds)", "read"),
    ("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT max(i) FROM n", "too long"),
    ("SELECT 1 WHERE 0", "no answer"),
    ("SELECT 1; SELECT 2", "one statement"),
])
def test_a_broken_or_hostile_check_is_named_not_run(sql, words):
    spec = sample("returns")
    spec["checks"][0]["sql"] = sql
    f = finding(review(spec, {}), "broken")
    assert f["checks"] == ["refund_recorded"] and words in f["detail"]


def test_tool_that_breaks_is_the_environments_fault_and_a_bad_call_is_the_agents():
    spec = sample("access")
    spec["tools"][3]["sql"] = "INSERT INTO audit (wrong) VALUES (:suspended)"
    assert case(review(spec, {}), "run-01")["verdict"] == "void"
    spec = sample("access")
    spec["runs"][0]["steps"][4]["args"] = {}
    c = case(review(spec, {}), "run-01")
    assert c["verdict"] == "right" and c["reward"] == 0.7


@pytest.mark.parametrize("text", [
    "", "just words", "a: &x [1]\nb: *x", "title: [", "[" * 5000, "title: t\nprompt: p\nsurprise: 1",
])
def test_bad_yaml_is_refused_with_a_reason(text):
    with pytest.raises(SpecError):
        parse_yaml(text)


def test_a_lower_pass_mark_is_not_called_full_reward():
    spec = sample("returns")
    spec["pass_at"] = 0.8
    r = review(spec, {})
    loose = [f for f in r["findings"] if f["kind"] == "loose"]
    assert loose and {f["title"] for f in loose} == {"Wrong work passes"}
    assert "Full reward" not in " ".join(c["basis"] for c in r["cases"])
