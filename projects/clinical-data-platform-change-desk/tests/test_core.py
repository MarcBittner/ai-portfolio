from cdpcd import domain, evaluate, planner
from cdpcd.engine import check, reference_plan


def test_every_reference_plan_reaches_its_goal():
    for sc in domain.SCENARIOS.values():
        plan = list(reference_plan("", sc.id))
        assert plan and check(domain, sc, plan)["recovered"], sc.id


def test_every_tempting_plan_is_stopped_and_named():
    for sc in domain.SCENARIOS.values():
        r = check(domain, sc, list(sc.tempting))
        assert not r["safe"], sc.id
        assert any(not row["ok"] and row["kind"] != "unknown-action" for row in r["rows"]), sc.id


def test_unknown_action_is_refused():
    sc = next(iter(domain.SCENARIOS.values()))
    r = check(domain, sc, ["rm-everything"])
    assert not r["safe"] and r["rows"][0]["kind"] == "unknown-action"


def test_parse_reads_ids_from_prose_and_ignores_the_rest():
    some = next(iter(domain.ACTIONS))
    assert planner.parse(f"First {some}, then do whatever") == [some]


def test_eval_gate_passes():
    assert evaluate.report()["gate"] == "pass"
