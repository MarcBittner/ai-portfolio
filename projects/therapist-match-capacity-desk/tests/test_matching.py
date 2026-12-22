import pytest
from fastapi.testclient import TestClient

from matching import features, optimize, world
from matching.api import app, desk

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    desk.reset()


def test_retrieval_sql_matches_the_eligibility_rule():
    for member in desk.queue:
        expected = [t["id"] for t in desk.therapists if world.eligible(member, t)]
        assert features.retrieve(desk.db, member) == expected


def test_held_out_weeks_do_not_change_the_stay_rate():
    before = features.stay_rates(desk.db, features.HOLDOUT_WEEK)
    db, _, _ = world.build()
    db.execute("UPDATE past_match SET stayed = 1 - stayed WHERE week >= ?", (features.HOLDOUT_WEEK,))
    assert features.stay_rates(db, features.HOLDOUT_WEEK) == before


def test_integer_program_beats_first_come_on_a_known_case():
    queue = [{"id": 1, "waiting_days": 5}, {"id": 2, "waiting_days": 0}]
    options = {1: [(10, 0.8), (20, 0.7)], 2: [(10, 0.7)]}
    slots = {10: 1, 20: 1}
    assert optimize.first_come(queue, options, slots) == {1: 10}
    assert optimize.integer_program(queue, options, slots) == {1: 20, 2: 10}


@pytest.mark.parametrize("factor", [0.5, 1.0, 2.0])
def test_plan_respects_slots_and_never_loses_to_first_come(factor):
    plan = client.get(f"/api/plan?slot_factor={factor}").json()
    names = [m["therapist"] for m in plan["members"] if m["therapist"]]
    limits = {t["name"]: round(t["open_slots"] * factor) for t in desk.therapists}
    assert all(names.count(n) <= limits[n] for n in set(names))
    assert plan["optimized"]["seen"] >= plan["first_come"]["seen"]
    assert plan["optimized"]["expected_keep"] >= plan["first_come"]["expected_keep"]


def test_member_detail_explains_the_ranking():
    detail = client.get(f"/api/members/{desk.queue[0]['id']}").json()
    scores = [t["score"] for t in detail["top"]]
    assert scores == sorted(scores, reverse=True) and detail["top"][0]["why"]
    assert client.get("/api/members/999999").status_code == 404


def test_simulation_keeps_more_members_with_the_integer_program():
    rows = {r["key"]: r for r in client.post("/api/simulate").json()}
    assert rows["optimized"]["kept_coming"] > rows["greedy"]["kept_coming"]
    for r in rows.values():
        assert r["matched"] + r["gave_up"] + r["still_waiting"] == r["arrived"]


@pytest.mark.parametrize(("key", "why"), [("leaky", "sessions_so_far"), ("boosted", "does not beat"), ("neural", "does not beat")])
def test_gate_rejects_and_keeps_the_live_model(key, why):
    version = client.post(f"/api/models/{key}").json()
    assert not version["promoted"] and why in version["reason"]
    assert client.get("/health").json()["live_model"] == "logistic"


def test_launch_model_beat_the_rules_and_unknown_candidate_is_404():
    rules, logistic = client.get("/api/models").json()["versions"]
    assert logistic["promoted"] and logistic["auc"] > rules["auc"]
    assert client.post("/api/models/nope").status_code == 404
    assert client.get("/").status_code == 200
