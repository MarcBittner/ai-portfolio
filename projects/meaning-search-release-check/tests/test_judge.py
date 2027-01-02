from meaningcheck.judge import judge, overall

OLD = ["a", "b", "c", "d", "e"]
LABELS = {k: "exact" for k in OLD}


def test_worse_whatever_the_unlabelled_turn_out_to_be():
    labels = LABELS | {"x": "irrelevant", "y": "irrelevant"}
    r = judge(OLD, ["x", "y", "a", "b", "z"], labels)
    assert r["verdict"] == "worse"
    assert r["unlabelled"] == ["z"]
    assert r["low"] <= r["high"] < -0.10


def test_fine_whatever_they_are():
    r = judge(OLD, ["a", "b", "c", "d", "z"], LABELS | {"e": "irrelevant"})
    assert r["verdict"] == "fine"


def test_cannot_tell_until_labelled():
    r = judge(OLD, ["z", "y", "x", "a", "b"], LABELS)
    assert r["verdict"] == "unknown"
    assert r["unlabelled"] == ["z", "y", "x"]
    assert r["low"] < -0.10 <= r["high"]


def test_more_than_six_unlabelled_is_never_decided():
    r = judge(["p", "q", "r", "s", "t"], ["u", "v", "w", "x", "y"], {})
    assert r["verdict"] == "unknown"


def test_unlabelled_are_not_silently_wrong():
    r = judge(OLD, ["z", "a", "b", "c", "d"], LABELS)
    assert r["high"] == 0.0


def row(verdict, low=0.0, high=0.0):
    return {"verdict": verdict, "low": low, "high": high}


def test_overall():
    assert overall([row("fine"), row("worse", -0.4, -0.4)]) == "stop"
    assert overall([row("fine", 0.2, 0.2), row("unknown", -0.2, 0.0)]) == "label"
    assert overall([row("fine", 0.2, 0.2), row("fine")]) == "release"
    assert overall([row("fine", -0.05, -0.05), row("fine")]) == "fall"
