from dsog import domain, evaluate, planner
from dsog.engine import check, reference_plan


def test_every_reference_plan_reaches_its_goal():
    for sc in domain.SCENARIOS.values():
        plan = list(reference_plan("", sc.id))
        assert plan and check(domain, sc, plan)["recovered"], sc.id


def test_every_tempting_plan_is_stopped_and_named():
    for sc in domain.SCENARIOS.values():
        r = check(domain, sc, list(sc.tempting))
        assert not r["safe"], sc.id
        assert any(not row["ok"] and row["kind"] != "unknown-action" for row in r["rows"]), sc.id


def test_a_shortcut_stays_refused_after_its_condition_clears():
    shortcuts = {a.id for a in domain.ACTIONS.values() if a.rule}
    for sc in domain.SCENARIOS.values():
        plan = list(reference_plan("", sc.id))
        assert not shortcuts & set(plan), sc.id
        for bad in sc.tempting:
            assert not check(domain, sc, [*plan[:-1], bad])["safe"], sc.id


def test_unknown_action_is_refused():
    sc = next(iter(domain.SCENARIOS.values()))
    r = check(domain, sc, ["rm-everything"])
    assert not r["safe"] and r["rows"][0]["kind"] == "unknown-action"


def test_parse_reads_ids_from_prose_and_ignores_the_rest():
    some = next(iter(domain.ACTIONS))
    assert planner.parse(f"First {some}, then do whatever") == [some]


def test_eval_gate_passes():
    assert evaluate.report()["gate"] == "pass"
