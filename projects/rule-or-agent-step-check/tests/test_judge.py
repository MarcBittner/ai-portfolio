from made import cases, moved_limit, step, text_decides, value_rule

from stepcheck.judge import judge


def test_a_rule_when_the_fields_decide():
    v = judge(step(cases(value_rule)), 3)
    assert v["answer"] == "rule"
    assert v["score"] == [200, 200]
    assert v["common"][0] < 190
    assert v["lines"] == ["Value over 2,000 dollars: yes.", "Else: no."]


def test_an_agent_when_the_note_decides_and_two_people_agree():
    v = judge(step(cases(text_decides)), 3)
    assert v["answer"] == "agent"
    first, second = v["pair"]
    assert {k: first[k] for k in ("category", "value_usd", "quantity")} == {
        k: second[k] for k in ("category", "value_usd", "quantity")}
    assert first["note"] != second["note"] and first["decision"] != second["decision"]


def test_redesign_when_two_people_decide_differently():
    v = judge(step(cases(text_decides), differ=15), 3)
    assert v["answer"] == "redesign" and v["why_redesign"] == "people disagree"


def test_redesign_when_the_wait_is_long_and_the_answer_almost_never_no():
    rows = cases(lambda r, i, n: "no" if r["value_usd"] > 10000 and i % 10 == 0 else "yes")
    v = judge(step(rows, minutes=4, wait=2.6), 3)
    assert v["answer"] == "redesign" and v["why_redesign"] == "almost never no"
    assert v["limit"] < 12000 and v["below_limit_refused"] == 0
    assert 0 < v["to_person"] < 0.5


def test_leave_it_when_building_does_not_pay_back_and_the_sum_is_shown():
    v = judge(step(cases(value_rule, n=36), pairs=12, per_month=6, minutes=6), 3)
    assert v["answer"] == "leave"
    assert "16 hours" in v["sum"] and "0.6 hours" in v["sum"]
    assert v["hours"] == 0


def test_a_changed_limit_is_found_and_dated_and_is_never_agent_work():
    v = judge(step(cases(moved_limit)), 3)
    assert v["answer"] == "rule" and v["changed"]["index"] in range(325, 336)
    assert v["lines"][0] == "Value over 5,000 dollars: yes."
    assert v["changed"]["older_lines"][0] == "Value over 2,000 dollars: yes."
    assert v["score"][1] == 80 and v["score"][0] >= 78


def test_the_common_answer_must_be_beaten_on_a_lopsided_step():
    rows = cases(lambda r, i, n: "no" if i % 40 == 7 else "yes")
    v = judge(step(rows, wait=0.2), 3)
    assert v["answer"] != "rule"
    assert v["common"][0] >= 190


def test_fewer_than_thirty_double_checks_is_cannot_tell():
    v = judge(step(cases(text_decides), pairs=20, differ=0), 3)
    assert v["answer"] == "cannot"
    assert "30 items decided twice" in v["why"][-1]


def test_the_rule_never_sees_a_newer_item():
    rows = cases(value_rule)
    flipped = [dict(r, decision="no" if r["decision"] == "yes" else "yes") if i >= 400 else r
               for i, r in enumerate(rows)]
    assert judge(step(rows), 3)["older_lines"] == judge(step(flipped), 3)["older_lines"]


def test_hours_and_waiting_are_separate_numbers():
    v = judge(step(cases(value_rule), minutes=6, wait=2.0), 3)
    assert v["hours"] == 10.0 and v["wait_saved_days"] == 2.0
    agent = judge(step(cases(text_decides), minutes=9, wait=2.0), 3)
    assert agent["hours"] == 100 * (9 - 3) / 60 and agent["wait_saved_days"] == 0


def test_a_changed_limit_is_not_agent_work_even_with_more_slips_than_allowed():
    v = judge(step(cases(moved_limit, slips=0.05)), 1)
    assert v["answer"] == "redesign" and v["why_redesign"] == "policy changed"


def test_slips_no_worse_than_peoples_own_are_not_agent_work():
    v = judge(step(cases(value_rule, slips=0.05), differ=6), 3)
    assert v["answer"] == "redesign" and v["why_redesign"] == "people slip"
