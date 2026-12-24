"""The guided path on the sample, the visitor's own files, and rough handling."""
import pytest
from fastapi.testclient import TestClient

from rollout import sample
from rollout.main import app

client = TestClient(app)
TRAP = {"reviewer": "Incident senior A", "team": "Course delivery", "area": "assessments", "hours": 2}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def post(path="review", status=200, **body):
    r = client.post(f"/api/{path}", json=body)
    assert r.status_code == status, r.text
    return r.json()


def advice(result):
    return {t["team"]: t["advice"] for t in result["teams"]}


START = {"Billing": "narrow", "Course delivery": "hold", "Incident reporting": "widen", "Integrations": "narrow",
         "Mobile": "hold", "Sign-in and access": "hold"}


def test_the_sample_opens_with_a_misleading_raw_rate():
    r = post()
    assert advice(r) == START
    billing = r["teams"][0]
    assert billing["compare"]["raw_gap"] < 0 < billing["compare"]["low"]
    assert r["org"]["raw_safer_but_worse"] == ["Billing"]


def test_the_obvious_loan_fixes_one_team_and_breaks_the_lender():
    assert advice(post(loans=[TRAP])) == {**START, "Course delivery": "widen", "Incident reporting": "hold"}


def test_the_suggested_loans_fix_both_teams_and_cost_nobody():
    r = post("loans/suggest")
    assert advice(r) == {**START, "Course delivery": "widen", "Integrations": "hold"}
    assert advice(post(loans=r["loans"])) == advice(r)


def test_loans_that_cannot_be():
    assert "only has" in post(status=422, loans=[{**TRAP, "hours": 7}])["problems"][0]
    assert "no recent code" in post(status=422, loans=[{**TRAP, "team": "Billing"}])["problems"][0]


def test_going_against_the_advice_needs_a_reason_and_is_written_down():
    assert "written reason" in post("note", 422, decisions={"Billing": {"action": "hold"}})["problems"][0]
    text = post("note", decisions={"Billing": {"action": "hold", "reason": "Release freeze until January"}})["text"]
    assert "Hold Billing at whole team." in text
    assert "goes against the advice to narrow. Reason given: Release freeze until January" in text
    assert "cannot widen" in post("note", 422, decisions={"Billing": {"action": "widen", "reason": "x" * 20}})["problems"][0]
    assert "No such team" in post("note", 422, decisions={"Nobody": {}})["problems"][0]


def test_own_files_give_the_same_answer_as_the_sample():
    own = post(changes_csv=sample.changes_csv(), reviewers_csv=sample.REVIEWERS, as_of="2026-12-07", scopes=sample.SCOPES)
    assert own == post()


def test_a_tiny_own_file_gets_a_careful_answer():
    r = post(changes_csv="id,team,area,risk,author,reviewer,ai,lines,review_minutes,merged,failed\n"
                         "1,Core,api,low,x,y,yes,40,5,2026-01-05,no\n",
             reviewers_csv="reviewer,team,hours_per_week,areas\ny,Core,0,api\n")
    assert r["as_of"] == "2026-01-06" and r["teams"][0]["gates"][0]["ok"] is False


@pytest.mark.parametrize("body", [
    {"changes_csv": "x"}, {"changes_csv": "", "reviewers_csv": ""}, {"rules": {"margin": 99}}, {"rules": {"pace": "fast"}},
    {"changes_csv": sample.changes_csv(), "reviewers_csv": sample.REVIEWERS, "as_of": "2020-01-01"},
    {"scopes": {"Billing": 9}}, {"surprise": 1}, {"loans": [{**TRAP, "hours": -1}]}])
def test_wrong_input_is_refused_with_words(body):
    assert post(status=422, **body)["problems"]


def test_oversized_request():
    assert client.post("/api/review", content=b"x" * 2_000_001).status_code == 413


def test_one_visitor_does_not_change_another():
    post(loans=[TRAP], rules={"margin": 20}, scopes={"Billing": 1})
    assert advice(post()) == START
