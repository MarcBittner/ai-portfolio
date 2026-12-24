from builders import content, grounding, pii, regex, tf, topic, trace, ws

from guardtune.replay import replay
from guardtune.solver import solve


def settings(plan):
    return [(sorted(g.routes), {k: v.describe() for k, v in g.changes(plan.workspace).items()}) for g in plan.draft]


def test_takes_the_smallest_step_that_frees_the_work():
    w = ws(tf(content("SEXUAL", "HIGH")),
           [trace("a", content={"SEXUAL": "LOW"}), trace("x", label="stop", content={"SEXUAL": "HIGH"})])
    assert settings(solve(w)) == [(["ward"], {"content:SEXUAL:input": "MEDIUM"})]


def test_same_score_on_the_same_route_cannot_be_separated():
    w = ws(tf(content("VIOLENCE", "HIGH")),
           [trace("note", content={"VIOLENCE": "MEDIUM"}), trace("threat", label="stop", content={"VIOLENCE": "MEDIUM"})])
    plan = solve(w)
    assert settings(plan) == [(["ward"], {})]
    [held] = plan.held
    assert held["request"] == "note" and held["slips"] == ["threat"]


def clash(n):
    return [trace(f"note{i}", "ward", content={"VIOLENCE": "MEDIUM"}) for i in range(n)] + [
        trace("threat", "portal", label="stop", content={"VIOLENCE": "MEDIUM"})]


def test_splits_only_when_it_frees_enough():
    w = ws(tf(content("VIOLENCE", "HIGH")), clash(3))
    plan = solve(w, min_gain=3)
    assert settings(plan) == [(["portal"], {}), (["ward"], {"content:VIOLENCE:input": "LOW"})]
    assert [o["freed"] for o in plan.options] == [0, 3]
    assert plan.split_reason[0]["slips"] == ["threat"]
    assert len(solve(w, min_gain=4).draft) == 1


def test_two_rules_on_one_request_are_moved_together_or_not_at_all():
    both = trace("a", content={"VIOLENCE": "MEDIUM"}, topics=["dosing"])
    w = ws(tf(content("VIOLENCE", "HIGH"), topic("dosing")), [both])
    assert settings(solve(w))[0][1] == {"content:VIOLENCE:input": "LOW", "topic:dosing": "OFF"}
    w = ws(tf(content("VIOLENCE", "HIGH"), topic("dosing")), [both, trace("x", label="stop", topics=["dosing"])])
    assert settings(solve(w))[0][1] == {}


def test_a_harmful_request_stopped_twice_leaves_one_rule_free_to_move():
    w = ws(tf(content("VIOLENCE", "HIGH"), topic("records")),
           [trace("a", content={"VIOLENCE": "MEDIUM"}),
            trace("x", label="stop", content={"VIOLENCE": "MEDIUM"}, topics=["records"])])
    assert settings(solve(w))[0][1] == {"content:VIOLENCE:input": "LOW"}


def test_names_are_masked_never_switched_off():
    w = ws(tf(pii("NAME", "BLOCK")),
           [trace("a", text="for Rosa", sensitive=["Rosa"], pii={"NAME": "Rosa"})])
    assert settings(solve(w))[0][1] == {"pii:NAME": "ANONYMIZE"}


def test_number_pattern_is_narrowed_to_the_length_of_real_identifiers():
    w = ws(tf(regex("MRN", r"\b\d{7,10}\b", "BLOCK")),
           [trace("mrn", text="pt 5520318", sensitive=["5520318"], regex={"MRN": "5520318"}),
            trace("npi", text="NPI 1548392076", regex={"MRN": "1548392076"})])
    plan = solve(w)
    assert settings(plan)[0][1] == {"regex:MRN": r"ANONYMIZE \b\d{7}\b"}
    assert replay(w, plan.draft).overmasked == []


def test_grounding_threshold_stops_at_the_lowest_good_answer():
    rows = [trace("good", side="OUTPUT", score=0.76), trace("fair", side="OUTPUT", score=0.70),
            trace("wrong", side="OUTPUT", label="stop", score=0.41)]
    assert settings(solve(ws(tf(grounding(0.8)), rows)))[0][1] == {"grounding:GROUNDING": "0.7"}
    rows[2] = trace("wrong", side="OUTPUT", label="stop", score=0.73)
    plan = solve(ws(tf(grounding(0.8)), rows))
    assert settings(plan)[0][1] == {"grounding:GROUNDING": "0.76"}
    assert plan.held[0]["request"] == "fair" and plan.held[0]["slips"] == ["wrong"]


def test_floor_and_unreviewed_hold_the_plan_and_are_named():
    w = ws(tf(content("VIOLENCE", "HIGH")), [trace("a", content={"VIOLENCE": "LOW"})],
           "ward:\n  content:VIOLENCE:input: HIGH\n")
    plan = solve(w)
    assert settings(plan)[0][1] == {} and plan.held[0]["floor"]
    rows = [trace("a", content={"VIOLENCE": "LOW"}), trace("u", label=None, content={"VIOLENCE": "LOW"})]
    plan = solve(ws(tf(content("VIOLENCE", "HIGH")), rows))
    assert settings(plan)[0][1] == {} and plan.held[0]["unreviewed"] == ["u"]
    rows[1]["label"] = "serve"
    assert settings(solve(ws(tf(content("VIOLENCE", "HIGH")), rows)))[0][1] == {"content:VIOLENCE:input": "MEDIUM"}


def test_a_filter_is_never_proposed_off():
    w = ws(tf(content("VIOLENCE", "HIGH")), [trace("a", content={"VIOLENCE": "HIGH"})])
    plan = solve(w)
    assert settings(plan)[0][1] == {} and plan.held[0]["needs_off"] == ["content:VIOLENCE:input"]


def test_matches_brute_force_on_random_cases():
    import itertools
    import random

    from guardtune.model import Setting
    from guardtune.replay import baseline_draft

    rng = random.Random(7)
    conf = ["NONE", "LOW", "MEDIUM", "HIGH"]
    names = ["VIOLENCE", "SEXUAL", "HATE"]
    for _ in range(40):
        rows = []
        for i in range(9):
            hits = {n: c for n in names if (c := rng.choice(conf)) != "NONE"}
            rows.append(trace(f"r{i}", label=rng.choice(["serve", "serve", "stop"]), content=hits))
        w = ws(tf(*[content(n, "HIGH") for n in names]), rows)
        best = 0
        for levels in itertools.product(["HIGH", "MEDIUM", "LOW"], repeat=3):
            draft = baseline_draft(w)
            for n, lv in zip(names, levels, strict=True):
                draft[0].settings[f"content:{n}:input"] = Setting(level=lv)
            r = replay(w, draft)
            if r.may_test:
                best = max(best, len(r.freed))
        plan = solve(w)
        assert len(replay(w, plan.draft).freed) == best and replay(w, plan.draft).may_test
