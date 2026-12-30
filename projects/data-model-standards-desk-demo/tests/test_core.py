import pytest
from fastapi.testclient import TestClient

from modeldesk import api, engine, samples

client = TestClient(api.app)
EVERY = [r["id"] for r in engine.RULES]
FAILS = {
    "stg_ad_spend": set(),
    "stg_survey_responses": {"tests"},
    "dim_market": {"keytest", "tests", "columns"},
    "fct_spend_daily": {"work"},
    "fct_support_by_market": {"layering", "refs"},
    "rpt_spend_weekly": {"star", "dates", "keytest", "tests", "described", "columns", "refs", "cents"},
}


def failed(model, sql, spec):
    return {c["id"] for c in engine.review(model, sql, spec, EVERY)["checks"] if not c["passed"]}


@pytest.mark.parametrize("m", samples.MODELS, ids=lambda m: m["name"])
def test_each_sample_fails_exactly_what_it_should(m):
    assert failed(m["name"], m["sql"], m["spec"]) == FAILS[m["name"]]


@pytest.mark.parametrize("m", samples.MODELS, ids=lambda m: m["name"])
def test_each_repair_meets_every_standard(m):
    assert failed(m["name"], m.get("fix_sql", m["sql"]), m.get("fix_spec", m["spec"])) == set()


def test_rewrite_gives_the_same_rows_for_less_work():
    slow = engine.execute(samples.FCT_SLOW_SQL)
    fast = engine.execute(samples.FCT_FAST_SQL)
    assert sorted(slow[1]) == sorted(fast[1])
    assert slow[2] > 4 * fast[2]


def test_review_over_http_counts_the_repeats_and_explains_refusals():
    m = samples.MODELS[1]
    body = client.post("/api/review", json={"name": m["name"], "sql": m["sql"], "spec": m["spec"]}).json()
    assert body["tests"][0] == {"test": "unique response_id", "failing": 12, "passed": False,
                                "note": "repeated rows for the same key"}
    bad = client.post("/api/review", json={"name": "stg_x", "sql": "DELETE FROM raw_ad_spend", "spec": ""})
    assert bad.status_code == 422 and "SELECT" in bad.json()["detail"]
    typo = client.post("/api/review", json={"name": "stg_x", "sql": "SELECT 1 a", "spec": "uniqe: a"})
    assert typo.status_code == 422 and "line 1" in typo.json()["detail"]


def test_rollout_lists_who_a_proposal_would_hit():
    before = {m["name"]: m["todo"] for m in engine.rollout(engine.DEFAULT_RULES)}
    after = {m["name"]: m["todo"] for m in engine.rollout(EVERY)}
    assert not before["fct_spend_daily"] and after["fct_spend_daily"]
    assert client.get("/health").json() == {"ok": True}
    assert "made up" in client.get("/").text
