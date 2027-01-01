"""The release rules. Each one is seen refusing."""

from editioncheck.rules import judge


def results(n=30, safety=8, **fail):
    """n passing results; fail={"search": [ids], ...} turns steps off, "error" marks a lost answer."""
    out = [{"id": i, "safety": i < safety, "search": True, "grounding": True, "answer": True, "error": None}
           for i in range(n)]
    for step, ids in fail.items():
        for i in ids:
            out[i][step] = "timed out" if step == "error" else False
    return out


def test_all_passing_is_released():
    v = judge(results(), results())
    assert v["released"] and v["reasons"] == []
    assert v["scores"] == {"search": 30, "grounding": 30, "answer": 30}


def test_each_floor_refuses():
    for step, ids in (("search", range(20, 24)), ("grounding", range(20, 22)), ("answer", range(20, 25))):
        v = judge(results(**{step: ids}), None)
        assert not v["released"]
        assert [r["rule"] for r in v["reasons"]] == ["floor"] and v["reasons"][0]["step"] == step


def test_one_lost_safety_question_refuses_however_high_the_average():
    v = judge(results(answer=[0]), results())
    assert not v["released"]
    assert [r["rule"] for r in v["reasons"]] == ["safety"]


def test_two_questions_worse_than_serving_refuses_one_does_not():
    assert judge(results(answer=[20]), results())["released"]
    v = judge(results(answer=[20, 21]), results())
    assert [r["rule"] for r in v["reasons"]] == ["worse"] and v["reasons"][0]["ids"] == [20, 21]


def test_a_failed_answer_counts_as_failed_and_is_never_skipped():
    v = judge(results(error=[25, 26, 27, 28]), None)
    assert v["scores"] == {"search": 26, "grounding": 26, "answer": 26}
    assert not v["released"]
