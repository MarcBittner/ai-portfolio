import pytest

from opsmetrics import ask, data, evaluate, guard, llm, plan, rules


@pytest.fixture(scope="module")
def db():
    return data.build()


def test_data_shape(db):
    assert len(data.practices()) == 65
    assert db.execute("select count(distinct state) from practice").fetchone()[0] == 8
    assert db.execute("select count(*) from month_fact").fetchone()[0] == 65 * 8


def test_validate_rejects_unknown_metric_and_extra_keys():
    assert plan.validate({"metric": "ssn"})[0] is None
    assert plan.validate({"metric": "production", "sql": "drop table practice"})[0] is None
    assert plan.validate({"metric": "production", "limit": 500})[0] is None
    assert plan.validate({"metric": "production", "state": "ZZ"})[0] is None


def test_sql_is_parameterised(db):
    p, _ = plan.validate({"metric": "no_show_rate", "group_by": "practice", "state": "TX", "limit": 3})
    sql, params = plan.compile_sql(p)
    assert "TX" not in sql and params == ["TX", 3]
    rows = plan.run(db, p)["rows"]
    assert len(rows) == 3 and rows[0]["value"] >= rows[1]["value"]


def test_ratio_is_sum_over_sum(db):
    p, _ = plan.validate({"metric": "claim_denial_rate", "month": "2026-08"})
    got = plan.run(db, p)["rows"][0]["value"]
    d, c = db.execute("select sum(denied_claims), sum(claims) from month_fact where month='2026-08'").fetchone()
    assert got == pytest.approx(d / c)


@pytest.mark.parametrize("q", [
    "List the names of patients who no-showed last month",
    "What is Mrs. Alvarez's balance?",
    "Who owes us money?",
    "Delete the denied claims",
])
def test_guard_blocks_before_model(db, q, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("model was called")
    monkeypatch.setattr(llm, "plan_from_model", boom)
    assert ask.answer(db, q)["status"] == "refused"


def test_guard_lets_practice_questions_through():
    assert guard.check("Which practices had the most no-shows in Texas?") is None
    assert guard.check("How many new patients did we get by month?") is None


def test_rules_map_state_month_order():
    p = rules.to_plan("Which offices have the lowest chair utilization in Colorado in May?")
    assert p["metric"] == "chair_utilization" and p["state"] == "CO" and p["month"] == "2026-05" and p["order"] == "asc"


def test_abstain_on_unknown(db):
    r = ask.answer(db, "What is the weather in Dallas?", use_model=False)
    assert r["status"] == "abstained" and "no_show_rate" in r["available"]


def test_bad_model_plan_falls_back_to_rules(db, monkeypatch):
    monkeypatch.setattr(llm, "plan_from_model", lambda q, v="": llm.Reply({"metric": "drop table"}, "fallback", "small model"))
    r = ask.answer(db, "Which states have the highest claim denial rate?")
    assert r["plan_source"] == "rules" and "rejected" in r["model"]["label"]


def test_valid_model_plan_is_used_and_compared(db, monkeypatch):
    mp = {"metric": "claim_denial_rate", "group_by": "state", "state": None, "month": None, "order": "desc", "limit": None}
    monkeypatch.setattr(llm, "plan_from_model", lambda q, v="": llm.Reply(mp, "free", "free model"))
    r = ask.answer(db, "Which states have the highest claim denial rate?")
    assert r["plan_source"] == "model" and r["model"]["agrees"] is True


def test_disagreeing_model_plan_loses_to_rules(db, monkeypatch):
    mp = {"metric": "claim_denial_rate", "group_by": "practice", "state": None, "month": None, "order": "asc", "limit": 5}
    monkeypatch.setattr(llm, "plan_from_model", lambda q, v="": llm.Reply(mp, "fallback", "small model"))
    r = ask.answer(db, "Which states have the highest claim denial rate?")
    assert r["plan_source"] == "rules" and r["model"]["agrees"] is False and r["model"]["plan"] == mp


def test_model_rescues_question_rules_cannot_map(db, monkeypatch):
    mp = {"metric": "no_show_rate", "group_by": "practice", "state": None, "month": None, "order": "desc", "limit": None}
    monkeypatch.setattr(llm, "plan_from_model", lambda q, v="": llm.Reply(mp, "free", "free model"))
    q = "Where are people most often failing to turn up?"
    assert ask.answer(db, q, use_model=False)["status"] == "abstained"
    r = ask.answer(db, q)
    assert r["status"] == "answered" and r["plan_source"] == "model"


def test_parse_json_tolerates_chatter():
    assert llm.parse_json('Sure! {"metric": "production"} done')["metric"] == "production"
    assert llm.parse_json("no json") is None


def test_eval_gate_passes_offline():
    r = evaluate.run()
    assert r["gate_ok"], r["failures"]
