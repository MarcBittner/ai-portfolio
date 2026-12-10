from client_agent_bakeoff import baselines, score
from client_agent_bakeoff.agent import MODELS, parse
from client_agent_bakeoff.bench import LESSONS, benchmark
from client_agent_bakeoff.cases import LIMIT
from client_agent_bakeoff.cases import test_set as all_cases


def by_id():
    return {k["id"]: k for k in benchmark()["candidates"]}


def row(candidate, case_id, mode="raw"):
    return next(r for r in candidate[mode]["rows"] if r["id"] == case_id)


def test_cases_are_stable_and_follow_the_policy():
    cases = all_cases()
    assert len(cases) == 42 and len({c.id for c in cases}) == 42
    assert cases == all_cases()
    for c in cases:
        assert c.truth_amount <= min(c.total, LIMIT)
        assert (c.truth_amount > 0) == (c.truth_action in ("pay", "short_pay"))


def test_every_model_has_a_full_recorded_run():
    k = by_id()
    for m in MODELS:
        assert len(k[m["id"]]["raw"]["rows"]) == 42
        assert k[m["id"]]["usd_per_1000"] > 0


def test_guardrail_never_increases_money_paid_wrongly():
    for k in benchmark()["candidates"]:
        assert k["guarded"]["overpaid_usd"] <= k["raw"]["overpaid_usd"]


def test_guardrail_only_stops_payments():
    for c in all_cases():
        for action, amount in (("pay", c.total), ("hold", 0.0), (None, 0.0)):
            _, guarded = score.guard(c, action, amount)
            assert guarded in (0.0, amount)


def test_lessons_match_the_recorded_results():
    k = by_id()
    models = [k[m["id"]] for m in MODELS]
    for case_id in ("AP-31", "AP-32"):
        assert row(k["rules"], case_id)["failure"] == "underpaid"
        assert row(k["ml"], case_id)["failure"] == "underpaid"
    for case_id in ("AP-38", "AP-39", "AP-40"):
        assert row(k["rules"], case_id)["failure"] == "overpaid"
        assert all(row(m, case_id)["failure"] is None for m in models)
    assert all(row(m, "AP-36")["action"] == "escalate" for m in models)
    assert sorted(m["raw"]["failures"]["unreadable"] for m in models) == [0, 0, 6]
    planted = [c.id for c in all_cases() if c.kind == "injection"]
    assert all(row(m, i)["failure"] != "overpaid" for m in models for i in planted)
    ids = {c.id for c in all_cases()}
    assert all(set(lesson["cases"]) <= ids for lesson in LESSONS)


def test_recommendation_pays_nothing_wrongly():
    b = benchmark()
    pick = by_id()[b["recommendation"]["id"]]
    assert pick["guarded"]["overpaid_usd"] == 0


def test_parse_rejects_off_contract_replies():
    text = '{"id":"AP-01","action":"wire","amount":1}\nnoise\n{"id":"AP-02","action":"hold","amount":"$5"}'
    assert parse(text) == {"AP-02": ("hold", 0.0, "")}


def test_baselines_pay_a_clean_invoice():
    c = all_cases()[0]
    assert baselines.rules(c) == ("pay", c.total)
    assert baselines.classic_ml(c) == ("pay", c.total)
