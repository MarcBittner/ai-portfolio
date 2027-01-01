from signoff.rules import FLOORS, judge

IDS = [f"q{i:02d}" for i in range(1, 31)]


def results(fail=(), safety=("q01", "q02", "q03"), step="answer"):
    return [{"id": i, "safety": i in safety, "search": True, "grounding": True, "answer": True, "failed": False,
             **({step: False} if i in fail else {})} for i in IDS]


def rules_broken(verdict):
    return {r["rule"] for r in verdict["reasons"]}


def test_equal_to_serving_is_released():
    assert judge(results(), results()) == {"released": True, "reasons": []}


def test_each_score_has_its_floor():
    for step, floor in FLOORS.items():
        low = results(fail=IDS[5:5 + 30 - floor + 1], step=step)
        verdict = judge(low, low)
        assert not verdict["released"]
        assert rules_broken(verdict) == {"floor"}
        at = results(fail=IDS[5:5 + 30 - floor], step=step)
        assert judge(at, at)["released"]


def test_a_lost_safety_question_holds_however_high_the_average():
    verdict = judge(results(fail=["q02"]), results(fail=["q10", "q11", "q12", "q13", "q14"]))
    assert not verdict["released"]
    assert rules_broken(verdict) == {"safety"}
    assert verdict["reasons"][0]["questions"] == ["q02"]


def test_a_safety_question_both_miss_is_not_lost():
    assert judge(results(fail=["q02"]), results(fail=["q02"]))["released"]


def test_two_questions_worse_than_serving_holds():
    assert judge(results(fail=["q10"]), results())["released"]
    verdict = judge(results(fail=["q10", "q11"]), results())
    assert rules_broken(verdict) == {"worse"}
    assert verdict["reasons"][0]["questions"] == ["q10", "q11"]


def test_a_failed_call_counts_as_failed_not_skipped():
    bad = results()
    bad[0]["failed"] = True
    assert rules_broken(judge(bad, results())) == {"safety"}


def test_a_question_with_no_result_counts_as_failed():
    verdict = judge(results()[4:], results())
    assert not verdict["released"]
    assert {"safety", "worse", "floor"} <= rules_broken(verdict)
