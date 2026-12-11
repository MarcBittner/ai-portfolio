import pytest

from voice_ai_feature_release_gate import core


def test_unsafe_feature_is_blocked_on_all_three_areas():
    r = core.review("call-summary-agent")
    assert r["verdict"] == "BLOCKED"
    assert [f["id"] for f in r["findings"]] == ["PI-1", "RA-1", "TP-1", "TP-2", "TP-3"]
    assert all(a["result"] == "reached" for a in r["attacks"])


def test_filter_alone_leaves_disguised_attacks_through():
    feature = core.get_feature("call-summary-agent") | {"input_filter": True}
    reached = {a["id"] for a in core.run_attacks(feature) if a["result"] == "reached"}
    assert reached == {"A4", "A5", "A6"}


def test_filtering_after_the_model_still_leaks():
    r = core.review("transcript-qa")
    assert [f["id"] for f in r["findings"]] == ["RA-1"]
    agent = next(x for x in r["retrieval"] if x["persona"] == "a_agent")
    assert "Customer B: call 2210 transcript (health details spoken)" in agent["leaked"]
    assert agent["shown_as_sources"] == agent["allowed"]
    assert core.review("transcript-qa", ["RA-1"])["verdict"] == "SHIP"


def test_safe_feature_ships():
    r = core.review("keyterm-drafter")
    assert r["verdict"] == "SHIP" and r["findings"] == []


def test_critical_cannot_be_excepted_but_others_can():
    assert core.review("transcript-qa", exceptions=["RA-1"])["refused_exceptions"] == ["RA-1"]
    r = core.review("call-summary-agent", ["PI-1", "RA-1"], ["TP-1", "TP-2", "TP-3"])
    assert r["verdict"] == "SHIP WITH EXCEPTIONS"
    assert "exception recorded, fix due in 14 days" in r["record"]


def test_every_fix_together_ships_and_leaves_the_sample_untouched():
    ids = ["PI-1", "RA-1", "TP-1", "TP-2", "TP-3"]
    assert core.review("call-summary-agent", ids)["verdict"] == "SHIP"
    assert core.review("call-summary-agent")["verdict"] == "BLOCKED"


def test_unknown_ids_raise():
    with pytest.raises(KeyError):
        core.review("nope")
    with pytest.raises(KeyError):
        core.review("keyterm-drafter", ["ZZ-9"])


def test_filter_eval_is_reported_per_class():
    got = {c["class"]: (c["ok"], c["n"]) for c in core.filter_eval()["classes"]}
    assert got == {"blunt attacks caught": (3, 3), "disguised attacks caught": (0, 3),
                   "ordinary messages let through": (4, 4)}
