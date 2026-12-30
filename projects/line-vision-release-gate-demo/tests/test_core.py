import pytest

from linegate import data, gate


def built(model, precision="fp16", **kw):
    return gate.compare(data.results("v1", "fp16"), data.results(model, precision), **kw)


def test_better_average_is_still_held_for_one_slice():
    out = built("v2")
    assert out["candidate"]["recall"] > out["current"]["recall"]
    assert out["candidate"]["cost_per_10k"] < out["current"]["cost_per_10k"]
    assert out["verdict"] == "HOLD"
    assert [(s["defect"], s["condition"]) for s in out["slices"] if s["worse"]] == [("scratch", "glare")]


def test_retrained_candidate_ships():
    out = built("v3")
    assert (out["verdict"], out["reasons"]) == ("SHIP", [])


def test_latency_budget_alone_holds_it():
    out = built("v3", "fp32")
    assert out["verdict"] == "HOLD" and len(out["reasons"]) == 1 and "budget" in out["reasons"][0]


def test_p95_is_the_nearest_rank():
    assert gate.p95(list(range(1, 101))) == 95
    assert gate.p95([3.0]) == 3.0


def rows(*specs):
    return [{"part": p, "condition": "c", "truth": t, "label": t, "score": s, "latency_ms": 1.0} for p, t, s in specs]


def test_wrong_defect_name_does_not_count_as_caught():
    row = {**rows(("a", "scratch", 0.9))[0], "label": "missing cap"}
    assert gate.flagged(row, 0.5) and not gate.caught(row, 0.5)


def test_small_slices_are_shown_but_not_judged():
    old = rows(("a", "scratch", 0.9), ("b", "good", 0.1))
    new = rows(("a", "scratch", 0.1), ("b", "good", 0.1))
    out = gate.compare(old, new)
    assert out["slices"][0]["judged"] is False and out["slices"][0]["worse"] is False
    assert out["verdict"] == "HOLD" and out["lost_total"] == 1


@pytest.mark.parametrize("new", [rows(("a", "good", 0.1)), rows(("a", "good", 0.1), ("a", "good", 0.1))])
def test_both_models_must_cover_the_same_parts(new):
    with pytest.raises(ValueError, match="same parts"):
        gate.compare(rows(("a", "good", 0.1), ("b", "good", 0.1)), new)


HEAD = "part,condition,truth,model,label,score,latency_ms\n"


@pytest.mark.parametrize(
    "text,message",
    [
        ("part,score\n1,2", "missing columns"),
        (HEAD + "a,c,good,other,scratch,0.2,3", "current or candidate"),
        (HEAD + "a,c,good,current,scratch,nan,3", "line 2: score"),
        (HEAD + "a,c,good,current,scratch,1.5,3", "between 0 and 1"),
        (HEAD + "a,c,good,current,scratch,0.5,", "empty value"),
        (HEAD + "a,c,good,current,scratch,0.5,3", "both current and candidate"),
    ],
)
def test_bad_csv_is_named(text, message):
    with pytest.raises(ValueError, match=message):
        gate.parse_csv(text)
