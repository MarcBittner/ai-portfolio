import copy

import pytest

from optdesk import engine
from optdesk.data import DECISIONS, RADAR


def d(i):
    return copy.deepcopy(DECISIONS[i])


def test_weights_normalise_and_totals_are_weighted_average():
    r = engine.analyze(d(0))
    assert sum(r["weights"].values()) == pytest.approx(100, abs=0.2)
    eks = next(o for o in r["options"] if o["id"] == "eks")
    assert eks["total"] == pytest.approx((2 * 25 + 4 * 20 + 4 * 20 + 5 * 15 + 4 * 20) / 5, abs=0.05)


def test_knockout_option_never_recommended_even_with_top_score():
    dec = d(0)
    for o in dec["options"]:
        if o["id"] == "ec2":
            o["scores"] = dict.fromkeys(o["scores"], 5)
    r = engine.analyze(dec)
    assert r["recommendation"] != "ec2"
    assert r["options"][-1]["id"] == "ec2" and not r["options"][-1]["eligible"]


def test_all_options_failing_constraints_is_an_error():
    dec = d(0)
    for o in dec["options"]:
        o["knockouts"] = ["hipaa"]
    with pytest.raises(engine.InputError):
        engine.analyze(dec)


def test_weight_override_changes_winner_and_sensitivity_finds_it():
    base = engine.analyze(d(0))
    assert base["flips"], "default weights should have a flip point"
    f = base["flips"][0]
    shifted = engine._shifted(engine.normalise(d(0)["criteria"]), f["criterion"], f["at_weight"] / 100)
    assert engine._winner(d(0)["options"], shifted) == f["new_winner"]


def test_dominant_option_has_no_flip_and_is_robust():
    dec = d(2)
    for o in dec["options"]:
        if o["id"] != "hybrid":
            o["scores"] = dict.fromkeys(o["scores"], 1)
    r = engine.analyze(dec)
    assert r["flips"] == [] and r["robust"]


def test_invalid_scores_and_weights_rejected():
    dec = d(0)
    dec["options"][0]["scores"]["ops"] = 9
    with pytest.raises(engine.InputError):
        engine.analyze(dec)
    with pytest.raises(engine.InputError):
        engine.analyze(d(0), {c["id"]: 0 for c in d(0)["criteria"]})
    with pytest.raises(engine.InputError):
        engine.analyze(d(0), {"ops": -5})


def test_record_names_recommendation_and_exclusion():
    dec = d(1)
    rec = engine.decision_record(dec, engine.analyze(dec))
    assert "## Recommendation" in rec and "excluded, fails hipaa, no-train" in rec


def radar(i):
    return copy.deepcopy(RADAR[i])


def test_radar_gates():
    a = engine.advance(radar(0))
    assert not a["ok"] and len(a["blockers"]) == 3
    t = engine.advance(radar(1))
    assert not t["ok"] and t["blockers"] == ["needs a passed security review"]
    ok = radar(1)
    ok["security_review"] = "passed"
    assert engine.advance(ok)["ok"]
    assert engine.advance(radar(3))["blockers"] == ["already at the last stage"]
