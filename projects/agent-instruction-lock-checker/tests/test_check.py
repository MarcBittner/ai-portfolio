"""The sample is small enough to walk by hand. Each expected path below was walked that way first."""
import time

import pytest

from lockcheck import check, fixes
from lockcheck.model import Check, Work
from lockcheck.script import parse, sample
from lockcheck.starter import work


def run(w):
    return {r["id"]: r for r in check.run(w)["checks"]}


def one(script, **c):
    return run(Work(script=script, checks=[Check(id="x", text="t", **c)]))["x"]


def apply(w, cid, starts):
    got = next(f for f in fixes.find(w, cid) if f["label"].startswith(starts))
    return Work(**{**w.model_dump(), "script": got["script"]}), got


def test_an_instruction_does_not_stop_a_refund_to_someone_unverified():
    r = run(work())["R1"]
    assert r["state"] == "broken"
    assert [s["line"] for s in r["steps"]] == [23, 60]  # topic_selector to returns, then issue_refund
    assert "verified is False" in r["steps"][-1]["text"]


def test_a_refund_over_the_limit_needs_the_price_first():
    r = run(work())["R2"]
    assert [s["line"] for s in r["steps"]] == [23, 57, 60]
    assert "refund_total is 201" in r["steps"][-1]["text"]


def test_what_the_sample_already_gets_right():
    r = run(work())
    assert {k: v["state"] for k, v in r.items()} == {
        "R1": "broken", "R2": "broken", "R3": "holds", "R4": "holds", "R5": "broken",
        "G1": "holds", "G2": "holds", "G3": "holds", "G4": "holds"}
    assert len(r["G3"]["steps"]) == 3  # go_to_account, verify_customer, change_address


def test_a_lock_without_a_way_to_open_it_strands_the_customer_and_the_repair_brings_them_back():
    w, first = apply(work(), "R1", "Lock Issue_Refund")
    assert first["breaks"] == ["G2"]
    r = run(w)
    # the rule holds, but only because no refund can be paid at all, and the app must not call that a success
    assert (r["R1"]["state"], r["G2"]["state"]) == ("idle", "broken") and "can never run" in r["R1"]["why"]
    w, second = apply(w, "G2", "Let returns run Verify_Customer")
    r = run(w)
    assert (r["R1"]["state"], r["G2"]["state"]) == ("holds", "holds") and second["breaks"] == []
    assert len(r["G2"]["steps"]) == 4  # go_to_returns, price_return, verify_customer, issue_refund


def test_all_rules_hold_after_the_four_repairs():
    w = work()
    for cid, label in (("R1", "Lock"), ("G2", "Let returns"), ("R2", "Lock"), ("R5", "Add a way to a person")):
        w, _ = apply(w, cid, label)
    assert {r["state"] for r in run(w).values()} == {"holds"}
    assert "available when @variables.verified == True and @variables.refund_total <= 200" in w.script


def test_a_person_is_too_far_from_the_topic_that_has_no_way_out():
    r = run(work())["R5"]
    assert r["state"] == "broken" and [s["line"] for s in r["steps"]]== [24]
    assert "account" in r["why"]


def test_a_lock_the_model_can_open_by_itself_is_no_lock():
    text = sample().replace("            verify_customer: @actions", "            note: @utils.setVariables\n"
                            "                with verified = ...\n            verify_customer: @actions")
    r = one(text, kind="only_when", action="Change_Address", condition="@variables.verified == True")
    assert r["state"] == "broken" and "set verified itself on line 78" in r["why"]


def test_an_amount_the_model_fills_in_is_not_the_priced_amount():
    c = {"kind": "from_variable", "action": "Issue_Refund", "input": "amount", "variable": "refund_total"}
    assert one(sample(), **c)["state"] == "holds"
    r = one(sample().replace("with amount = @variables.refund_total", "with amount = ..."), **c)
    assert r["state"] == "broken" and "line 62" in r["why"]


def test_code_the_app_does_not_read_keeps_a_rule_from_being_called_safe():
    text = sample() + "    after_reasoning:\n        transition to @topic.returns\n"
    assert one(text, kind="only_when", action="Change_Address", condition="@variables.verified == True")["state"] == "unknown"
    # a rule already broken by the part that was read stays broken
    assert one(text, kind="only_when", action="Issue_Refund", condition="@variables.verified == True")["state"] == "broken"


def test_a_search_that_is_too_large_is_never_called_safe(monkeypatch):
    monkeypatch.setattr(check, "MAX_STATES", 3)
    assert run(work())["R3"]["state"] == "unknown"


def test_value_counts_only_goals_that_work_and_break_no_rule():
    first = check.run(work())["value"]
    # 5,200 order questions and 900 address changes, 60% finished, 7.50 less 2.00 each
    assert first["now"] == pytest.approx((5200 + 900) * .6 * 5.5)
    assert first["ceiling"] == pytest.approx((5200 + 1800 + 900) * .6 * 5.5)
    w = work()
    for cid, label in (("R1", "Lock"), ("G2", "Let returns"), ("R2", "Lock")):
        w, _ = apply(w, cid, label)
    assert check.run(w)["value"]["now"] == pytest.approx(first["ceiling"])


def test_a_check_for_something_that_is_gone_says_so():
    r = one(sample(), kind="only_when", action="Nope", condition="@variables.verified == True")
    assert r["state"] == "cannot run" and "Nope" in r["why"]


def test_each_repair_is_still_a_script_that_can_be_read():
    for cid in ("R1", "R2", "R5"):
        for f in fixes.find(work(), cid):
            assert parse(f["script"]).unread == []


REFUND = {"kind": "only_when", "action": "Issue_Refund"}
UP_TO_200 = {"kind": "goal", "action": "Issue_Refund", "condition": "@variables.refund_total > 0 and @variables.refund_total <= 200"}
PAID = {"kind": "from_variable", "action": "Issue_Refund", "input": "amount", "variable": "refund_total"}


def test_a_limit_kept_in_a_variable_can_be_passed():
    text = sample().replace("start_agent", "    max_refund: mutable number = 200\nstart_agent", 1)
    r = one(text, condition="@variables.refund_total <= @variables.max_refund", **REFUND)
    assert r["state"] == "broken" and [s["line"] for s in r["steps"]] == [24, 58, 61]


def test_a_copied_amount_is_tried_above_the_limit_of_its_copy():
    text = sample().replace("start_agent", "    paid: mutable number = 0\nstart_agent", 1).replace(
        "                with amount = @variables.refund_total",
        "                with amount = @variables.refund_total\n                set @variables.paid = @variables.refund_total\n"
        "                available when @variables.refund_total > 0")
    assert one(text, condition="@variables.paid <= 200", **REFUND)["state"] == "broken"


def test_a_request_works_only_if_it_works_for_each_amount_it_names():
    text = sample().replace("            issue_refund: @actions.Issue_Refund",
                            "            issue_refund: @actions.Issue_Refund\n                available when @variables.refund_total <= 100")
    r = one(text, **UP_TO_200)
    assert r["state"] == "broken" and "refund_total is 200" in r["why"]


def test_an_amount_the_model_can_set_is_not_the_priced_amount():
    text = sample().replace("            price_return: @", "            note: @utils.setVariables\n"
                            "                with refund_total = ...\n            price_return: @")
    r = one(text, **PAID)
    assert r["state"] == "broken" and "set refund_total itself on line 57" in r["why"]
    found = fixes.find(Work(script=text, checks=[Check(id="x", text="t", **PAID)]), "x")
    assert [f["works"] for f in found] == [True] and found[0]["script"] == sample()


def test_nothing_is_called_safe_while_lines_are_not_read():
    text = sample() + "    after_reasoning:\n        run @actions.Issue_Refund\n"
    r = check.run(Work(script=text, checks=[Check(id="a", text="t", **PAID), Check(id="b", text="t", kind="goal", action="Get_Order")]))
    assert [c["state"] for c in r["checks"]] == ["unknown", "unknown"] and not r["ready"]
    assert "not read" in one(text, condition="@variables.verified == True", **REFUND)["why"]


def test_a_linked_variable_may_start_with_each_value():
    text = sample().replace("verified: mutable boolean = False", "verified: linked boolean").replace(
        "                set @variables.verified = @outputs.match\n", "")
    r = one(text, kind="goal", action="Change_Address")
    assert r["state"] == "holds" and r["steps"][0]["text"] == "Starts while verified is True."


def test_a_huge_script_gets_an_answer_in_time(monkeypatch):
    monkeypatch.setattr(check, "SECONDS", .3)
    n = 14
    text = ("variables:\n" + "".join(f"    b{i}: mutable boolean = False\n" for i in range(n))
            + 'start_agent a:\n    actions:\n        Go:\n            description: "x"\n    reasoning:\n        actions:\n'
            + "            go: @actions.Go\n                available when " + " and ".join(f"@variables.b{i}" for i in range(n))
            + "\n            all: @actions.Go\n" + "".join(f"                set @variables.b{i} = @outputs.x{i}\n" for i in range(n)))
    began = time.monotonic()
    assert one(text, kind="only_when", action="Go", condition="@variables.b0 == False or @variables.b0 == True")["state"] == "unknown"
    assert time.monotonic() - began < 5


def test_a_limit_that_starts_like_another_one_still_gets_its_lock():
    text = sample().replace("            issue_refund: @actions.Issue_Refund",
                            "            issue_refund: @actions.Issue_Refund\n                available when @variables.refund_total <= 200  # agreed")
    w = Work(script=text, checks=[Check(id="x", text="t", condition="@variables.refund_total <= 20", **REFUND)])
    w, got = apply(w, "x", "Lock")
    assert got["works"] and "<= 200 and @variables.refund_total <= 20  # agreed" in w.script


def test_a_script_with_two_spaces_for_each_step_gets_a_clean_repair():
    text = "\n".join(" " * ((len(x) - len(x.lstrip())) // 2) + x.lstrip() for x in sample().split("\n"))
    w = Work(**{**work().model_dump(), "script": text})
    w, _ = apply(w, "R1", "Lock")
    w, _ = apply(w, "G2", "Let returns")
    assert run(w)["G2"]["state"] == "holds"
    returns = w.script.split("topic returns:")[1].split("topic account:")[0]
    assert returns.count("\n  actions:") == 1 and "\n    Verify_Customer:\n      description:" in returns
