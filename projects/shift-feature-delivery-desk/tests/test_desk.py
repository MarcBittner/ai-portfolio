from fastapi.testclient import TestClient

from shiftdesk import lifecycle
from shiftdesk.api import app
from shiftdesk.data import BOARD, REQUESTS
from shiftdesk.scope import get_request, scope

client = TestClient(app)


def proj(**kw):
    base = {"name": "p", "request": "same-day-pay", "stage": "design", "owner": "A", "design_reviewed": True, "rollback": True,
            "flag": True, "tests_pass": True, "done": [], "rollout_pct": 0, "observed": None}
    return {**base, **kw}


def test_every_need_piece_lands_in_v1_with_its_dependencies():
    for r in REQUESTS:
        names = {p["name"] for p in scope(r, 60)["v1"]}
        for p in r["pieces"]:
            if p["need"]:
                assert p["name"] in names and set(p["requires"]) <= names


def test_spare_budget_buys_best_value_per_day_and_defers_the_rest():
    req = get_request("same-day-pay")
    tight = scope(req, 7)
    assert tight["days"] == 7 and not tight["over_budget"]
    assert {p["name"] for p in tight["deferred"]} >= {"Earnings prediction model", "Weekly earnings chart"}
    wide = scope(req, 9)
    assert "Push message when pay lands" in {p["name"] for p in wide["v1"]}


def test_budget_below_the_necessary_pieces_is_flagged_not_trimmed():
    s = scope(get_request("same-day-pay"), 3)
    assert s["over_budget"] and s["days"] == 7 and "Split" in s["note"]


def test_deferred_piece_whose_dependency_is_missing_says_so():
    s = scope(get_request("rebook-crew"), 7)
    assert s["days"] == 7
    assert not [p for p in s["v1"] if p["name"] == "Favourite workers across locations"]


def test_build_gate_names_owner_design_and_rollback():
    codes = {i["code"] for i in lifecycle.gate(proj(owner=" ", design_reviewed=False, rollback=False), "build")}
    assert codes == {"owner", "design", "rollback"}


def test_deliver_gate_needs_built_pieces_tests_and_flag():
    codes = {i["code"] for i in lifecycle.gate(proj(stage="build", flag=False, tests_pass=False), "deliver")}
    assert codes == {"unbuilt", "tests", "flag"}
    need = [p["name"] for p in get_request("same-day-pay")["pieces"] if p["need"]]
    assert lifecycle.advance(proj(stage="build", done=need))["stage"] == "deliver"


def test_decision_rolls_back_on_guardrail_before_looking_at_the_metric():
    d = lifecycle.decide(proj(stage="iterate", observed={"metric": 99, "guardrail": 9}))
    assert d["decision"] == "roll back"


def test_decision_by_share_of_gap_for_a_metric_that_should_fall():
    p = proj(request="cancel-reason", stage="iterate", rollout_pct=25)
    assert lifecycle.decide({**p, "observed": {"metric": 24, "guardrail": 1}})["decision"] == "widen the rollout"
    assert lifecycle.decide({**p, "observed": {"metric": 30, "guardrail": 1}})["decision"] == "iterate on the design"
    assert lifecycle.decide({**p, "observed": {"metric": 14, "guardrail": 1}})["decision"] == "ship to everyone"


def test_board_shows_blockers_and_a_call():
    rows = {r["name"]: r for r in lifecycle.board()}
    assert len(rows) == len(BOARD)
    assert {i["code"] for i in rows["Rebook past crew"]["blockers"]} == {"owner", "design", "rollback"}
    assert rows["Cancellation reasons"]["decision"]["decision"] == "widen the rollout"


def test_api_round_trip():
    assert client.get("/health").status_code == 200
    assert "Shift feature delivery desk" in client.get("/").text
    r = client.post("/api/scope", json={"request": "weekend-fill", "budget_days": 12}).json()
    assert r["days"] <= 12 and r["v1"]
    assert client.post("/api/scope", json={"request": "nope", "budget_days": 5}).status_code == 404
    a = client.post("/api/advance", json=proj(owner="")).json()
    assert not a["advanced"] and a["issues"][0]["code"] == "owner"
